# Model lifecycle spike: promotion gate, saved models and rollback (#164)

Findings from the Model Lifecycle / Retraining Pipeline architecture spike. The forecast model
itself is in [forecasting.md](forecasting.md); this page covers what happens around it: which
run the restaurant sees, how a worse model is kept out, and how to go back.

- **Code:** `backend/db/24_model_lifecycle.sql`, `app/modules/forecasting/promotion.py`,
  `lifecycle_service.py`, `lifecycle_repository.py`, `model_store.py`, `rollback_service.py`
- **Command:** `backend/scripts/forecast_rollback.py`
- **Tests:** `tests/unit/test_forecasting_promotion.py`, `tests/unit/test_forecasting_model_store.py`,
  `tests/integration/test_model_lifecycle.py`

## 1. What changed since the issue was written

The issue planned retraining in GitHub Actions, as the Deployment Plan's decision table still
says, because Render's free tier has no background workers. #202 then added a scheduler
(`app/modules/forecasting/scheduler.py`) and a Render background worker to run it
(`powr-forecast-staging` in `infra/render.yaml`). That worker needs a paid plan, so it isn't
deployed, and no GitHub Actions workflow exists either: **where scheduled retraining runs is
an open team decision** (section 6). So the spike puts the lifecycle inside `run_forecast`,
which runs the same whichever way it is started: the worker's scheduler, a workflow, or the
demo script.

What #183 and #202 did not answer, and this spike adds:

- **No gate.** Every successful run went live: the API served the newest `done` run whatever
  its backtest said.
- **No rollback.** There was no way back to the previous forecast short of training again.
- **No saved models.** Only the forecasts were kept, so an earlier model could not be reused.

## 2. Definition of Done, and where each part is shown

| Definition of Done | Where | Evidence |
|---|---|---|
| Each version is stored with its backtest WAPE, outside the process that trained it | `forecast_runs` (metrics, settings, status) and `forecast_models` (boosters) in PostgreSQL | `test_a_degraded_model_is_rejected_and_the_api_keeps_serving_the_live_run` (2 models saved for the live run, none for the rejected one) |
| A deliberately degraded model is rejected (adapted: see section 4) | `promotion.decide`, called from `service.run_forecast` | `test_a_degraded_model_is_rejected_...` (a 1-round model beats seasonal naive but is worse than the live 30-round settings on the same days); the unit tests in `test_forecasting_promotion.py`, including a P90 regression |
| The restaurant is never left on an outdated forecast | the gate's rules, and the scheduler's retrain with the live settings | `test_a_run_that_does_not_beat_seasonal_naive_still_goes_live_marked_low_confidence`; `test_after_a_rejected_schedule_the_scheduler_retrains_with_the_live_settings`; the notice tests in `Forecast.test.tsx` and `DishForecast.test.tsx` |
| The API loads the live version | `live_forecast_runs`, read by `GET /api/forecast/latest` and the ingredient forecast | The API tests above call the real endpoint; `test_rollback_is_one_call_...` checks both readers |
| Rolling back is one command with no redeploy | `scripts/forecast_rollback.py restore` | `test_rollback_is_one_call_that_forecasts_again_from_the_saved_models`; `test_older_runs_lose_their_models_but_still_restore_by_retraining_from_settings`; `test_a_run_from_before_models_were_saved_restores_by_retraining`; `test_rollback_refuses_rejected_runs_and_other_restaurants_runs` |
| The choice (MLflow vs a Postgres table) and where secrets live are documented | Sections 3 and 6 below, and the Deployment Plan wiki page | — |

Everything runs on throwaway databases with made-up sales: no real restaurant data.

## 3. MLflow Model Registry or a Postgres table?

**Choice: a Postgres table.** MLflow's registry gives versions, aliases (such as a "champion"
alias for the live model) and lineage. But it needs a tracking server, a backend database and
an artifact store, all running and secured somewhere. powr already had a registry in all but
name: `forecast_runs` from #183 stores the model version, hyperparameters, training window and
backtest metrics for every run, per restaurant. What was missing was a pointer to the live run,
a status for rejected runs and somewhere to keep the boosters. Three small schema changes, with
the restaurant isolation and backups we already have, against a new service to run.

MLflow would be worth it with several model types, many people running experiments, or a need
to compare runs in a UI. None of those is true for one model family run by a scheduler.

## 4. The promotion gate: what it protects, and comparing like with like

The issue's Definition of Done said a new model goes live only if it is no worse than the live
one and beats seasonal naive. Taken literally, that harms the restaurant in two ways:

- **It can hold back new sales.** The gate rejects a model, not data, but a rejected run means
  the restaurant keeps an older forecast that leaves out the latest weeks. If the restaurant's
  pattern shifts and "last week again" briefly predicts better, the owner would be planning
  from a forecast that ignores the shift, and after 14 days from no forecast at all.
- **A new restaurant could see nothing**, if its first run does not beat seasonal naive.

What the gate should catch is a worse **model**, and that only happens when someone changes the
settings or the code. Retraining the same settings on more sales is not a regression. So:

1. **Same settings as the live run, or a first run: always goes live.** If it does not beat
   seasonal naive, both forecast pages show "Plan with extra margin" (`low_confidence` on the
   APIs), so the owner knows without losing the latest forecast.
2. **Changed settings: rejected if worse than the live settings on the same backtest days**,
   in WAPE (the P50 the pages show) or in P90 coverage, by more than 5 points. P90 matters
   because orders size safety stock from it (#73): a model with a better P50 and a P90 that
   sells out more often would cause stockouts, the costlier mistake.
3. **After a rejection the scheduler retrains with the live settings**, so the forecast stays
   current. If the scheduled defaults keep losing, the restaurant keeps a fresh forecast from
   the settings that work.

Comparing two sets of settings fairly is the subtle part. Two obvious ways are both wrong:

- **Compare with the WAPE saved on the live run.** Each run backtests the weeks before its own
  training end, so the two numbers cover different weeks. A quiet week can make a worse model
  look better.
- **Score the live run's saved models on the new weeks.** Those models were trained up to
  their own training end, and rolling-origin evaluation retrains at each origin. Scoring them
  on earlier origins would test them on days they were trained on.

So the live run's **settings** (its hyperparameters) are backtested again on the candidate's
origins. The backtest is seeded and each booster uses one thread, so the same settings give
the same scores: in the normal scheduled case no second backtest is run. It only costs extra
when someone changes the settings, which is exactly when the comparison matters. A code change
cannot be compared this way, as the old code is no longer deployed; that is what the backtest
before merging is for (checklist, section 8).

A rejected run keeps its metrics and the reason in `metrics.promotion`, but its final model is
not trained, as it would never be used.

## 5. Saving models

- **Format.** XGBoost's own UBJSON format (`save_raw("ubj")`), never pickle. XGBoost's Model IO
  documentation says its JSON and UBJSON formats stay loadable by later XGBoost versions, while
  pickle only promises the same version, and loading a pickle runs code.
- **Size.** Measured on a 300-round, depth-4 booster: about 445 KB raw, about 92 KB with zlib.
  A dish has three (P10, P50, P90), so about 270 KB a dish per run. The stakeholder restaurant
  has 214 active menu items (in-store and delivery copies count separately): about 58 MB per
  run, which matters on Neon's free tier.
- **Retention.** Only the live run and the one before it keep their models (`KEEP_MODEL_RUNS`),
  about 116 MB for that restaurant, whatever the schedule. Deleting a model never affects the
  current forecast: every run trains from scratch on all imported sales, which are kept.
  Forecasts, metrics and settings of every run stay, so an older run can still be restored by
  retraining with its settings (section 6). A count, not a time limit, because a time limit
  would keep 14 runs on a daily schedule (about 800 MB) and 2 on a weekly one.
- **Proof.** `test_a_saved_model_forecasts_exactly_like_the_original` reloads every model and
  gets identical forecasts.

## 6. Rollback, and where the secrets live

**Rollback forecasts again.** Pointing back at an old run would show forecasts whose 14 days
may be over. So `restore` forecasts the 14 days after the latest imported day (holiday effects
learned again from current history) and saves that as a new `done` run that becomes live. It
uses the old run's saved models when they are still kept, in seconds; otherwise it retrains
with the old run's saved settings on all imported sales, in minutes, and saves those models
so the restored run can itself be restored instantly. Its `metrics.rollback` names the restored run and the run it
replaced, so the history reads like an audit log. The next scheduled run is then compared with
the restored settings.

**Where retraining runs, and its secrets: an open decision.** The wiki's decision table says
GitHub Actions; the code since #202 runs on a Render worker; neither is running. The two
options:

| | Render background worker | GitHub Actions scheduled workflow |
|---|---|---|
| Cost | Paid plan (Starter, $7/month) | Free on public repositories |
| Code | Ready (`infra/render.yaml`, `scheduler.py`) | Needs a workflow and a run-once option for the scheduler |
| Database URL | Read from the backend service through a Blueprint reference; nothing in GitHub | A GitHub **environment** secret, limited to `master` and the forecast workflows: an exception to the rule that GitHub stores no application secrets (`docs/operations/deployment.md`) |
| Reliability | Checks every minute; catches up after a restart | Scheduled runs can start late under load, and pause after 60 days without repository activity |
| Rollback | From the worker's shell (the image includes `scripts/`) | A `workflow_dispatch` workflow sharing a `concurrency` group with the forecast workflow, so two runs never overlap |

Either way, everything a run produces (settings, scores, forecasts and models) is saved in
PostgreSQL, which an Actions runner, thrown away after each run, would require. The lifecycle
works unchanged with both. Until one is chosen, runs and rollbacks are started by hand from
`backend/` with the database URL set.

## 7. Limitations and open questions

- **The low-confidence notice is all-or-nothing for the run.** It says the forecast as a whole
  did not beat seasonal naive; it does not say which dishes. A per-dish flag would need the
  backtest's per-item scores in `dish_forecasts`.
- **The P90 tolerance of 5 points is a judgement call**, not tuned on real data yet.
- **Restoring a run from older code restores its settings, not its code.** Saved models only
  fit the features of the code that trained them, so a run from another `MODEL_VERSION` is
  retrained with its settings on the current code. Rolling back code is a Git revert and
  redeploy, as before.
- **Storage grows with menu size.** If menus reach hundreds of dishes, move the boosters to
  object storage (for example Cloudflare R2) and keep only their keys in `forecast_models`.
- **A rollback during a scheduled run** is not locked against it. The run could finish after
  the rollback and replace it. Running the rollback between scheduled runs avoids this; a lock on the restaurant's schedule row would close it.

## 8. Checklist for the next model change

1. Bump `MODEL_VERSION` if features, targets or the fallback change meaning.
2. Run `scripts/forecast_demo.py backtest` on imported history before merging, and check the
   model still beats seasonal naive and its P90 coverage stays near 90%. The gate cannot
   compare code changes, only settings.
3. Run `scripts/forecast_demo.py run` with any new settings: they go live only if they are no
   worse than the live settings on the same days.
4. Check `scripts/forecast_rollback.py list`: the new run is `LIVE`, and the previous one still
   has its models.
5. If the forecasts look wrong, run `restore` with the previous run's id. No redeploy needed.

## Sources

- MLflow documentation: Model Registry (registered models, versions, aliases)
- XGBoost documentation: Introduction to Model IO (JSON/UBJSON vs pickle, version compatibility)
- GitHub Actions documentation: `schedule`, `workflow_dispatch`, `concurrency`, environments
  and secrets
- Google Cloud: "MLOps: Continuous delivery and automation pipelines in machine learning"
  (continuous training with model validation before a model is served)
