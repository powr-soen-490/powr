# Demand forecasting

How the dish demand forecast is built from imported sales, trained, backtested and saved, how to
demo it, and the earlier baseline script in `ml/`. Back to the [README](../../README.md).

For #51, we tested ten manually selected dishes using imported Toast sales. The baseline script
compares two simple 14-day forecasts:

- **Seasonal naive:** repeat the previous week's sales for each of the next two weeks.
- **Moving average:** use the average daily sales from the previous 28 days.

It tests both methods at 12 weekly starting points using earlier sales only. The 14-day test
periods overlap. In the initial local test, moving average had lower WAPE.

To run it, prepare `ml/data/daily-sales.csv` with `item_id,date,quantity` columns and an optional
`item_name`. Include one row per item per day, including zero-sales days, over the same continuous
range of at least 147 days. Use non-voided, non-mock sales and choose items before the test period.
Only fill in zero when the import is complete; no sale does not necessarily mean the item was
available. Different POS item IDs are treated as different items.

The script does not create the CSV. `ml/data/` is git-ignored to protect restaurant data; obtain
the file privately or prepare it from your own imports. Do not commit real sales data.

## Database-backed training data

Forecasting training data is loaded from imported POS sales through
`app.modules.forecasting.service.get_training_data`. Call it with a database session,
`restaurant_id`, `provider`, and inclusive start/end dates. It returns rows containing
`item_id`, `item_name`, `business_date`, and exact-decimal `quantity`; it does not read or
generate a CSV.

The loader uses active, non-mock menu items and excludes voided lines and mock orders. A day is
included only when an import job's `last_completed_date` confirms that it was saved. Missing
sales are zero-filled only from each dish's first observed sale onward, and dates outside
confirmed import coverage remain absent. This avoids treating an incomplete import or
pre-availability days as zero demand. Historical sales before the requested range establish
whether a dish was already selling. The caller should select a continuous confirmed window
before training; an item with no observed sale in its imported history has no rows.

For model-ready rows, use `app.modules.forecasting.service.get_training_features` with the same
arguments. Each result includes a numeric `features` mapping and the target day's `quantity`.
Calendar features are one-hot day of week, month, and meteorological season. Holiday flags cover
US federal holidays (including observed dates and Juneteenth from 2021) and Florida statutory
holidays (including the day after Thanksgiving); dates observed on weekends use the adjacent
weekday. The price feature is the current menu item's price for every historical row, as price
history is not stored.

Time-series inputs include lags of 1, 7, 14, and 28 days and prior-only rolling means over 7 and
28 days. The service loads 28 days of additional history before the requested target window.
Missing lag/mean values are `None` unless the complete preceding calendar interval is covered;
the target day's quantity is never included in its own lag or rolling features.

## Dish-level XGBoost forecasts

`app.modules.forecasting.service.train_models` fits one XGBoost model per dish, using
three quantile boosters (P10, P50, and P90) packaged together as that dish's model. It accepts a
training date window, optional XGBoost parameters, and a boost-round count; defaults are in
`app.modules.forecasting.model`. Each booster is trained only on that dish's rows, and XGBoost
handles missing lag and rolling features as missing values. The dependency is XGBoost 2.1.4.

A "dish" here is one POS item ID, not one name. Restaurants often keep copies of their menu in
Toast, such as a marked-up menu for delivery apps, so the same dish can appear as two or three
items with the same or a similar name and different prices. Each copy is forecast on its own
sales. Names are not merged automatically: an identical name can belong to a different dish
(for example an entree plate filed under a pita name), and a renamed copy would not match.
Each copy has its own recipe, so the copies' forecasts add up correctly once they are turned
into ingredient usage. Delivery copies usually sell less, so their forecasts are noisier.

`app.modules.forecasting.service.forecast_models` accepts the trained models and imported
`DailyDishSales` history for the corresponding dishes. It returns 14 `DailyQuantileForecast`
rows per dish, one for each day after the last supplied history date. Forecasts are recursive:
the P50 prediction for a day is added to history before computing the following day's lag and
rolling features. Predictions are clamped at zero and quantiles are sorted if model output
crosses, so `0 <= P10 <= P50 <= P90`.

Items with fewer than 56 daily training rows skip XGBoost and use a low-confidence fallback.
For each forecast weekday, the fallback averages that weekday's available sales in the trailing
28 calendar days. If there are no observations for that weekday, it uses the average of all
available sales in that trailing window. P10, P50, and P90 are all set to the resulting average.
Each returned forecast row has `low_confidence=True` for this fallback and `False` for XGBoost.

## Holiday effects

A dish model sees each holiday at most once a year, and its two holiday flags mix days when the
restaurant is busier with days when it is quieter, so on its own it barely reacts to holidays.
`app.modules.forecasting.holiday_effects` learns them for the whole restaurant instead.
`features.holiday_event` names each event on its actual date: the federal and Florida holidays
plus Valentine's Day, Mother's and Father's Day, Halloween, Christmas Eve, New Year's Eve and
the days between Christmas and New Year's Eve (one event). On every earlier occurrence, all
dishes' sales that day are compared with the same weekday in the 4 weeks before (leaving out
closed and event days). The average ratio is shrunk toward 1 by the number of years known: one
year moves it halfway, two years two thirds. A dish's P10, P50 and P90 on an event day are
multiplied by that effect, after the recursive forecast, so the next days' lags are not
affected.

Effects use only sales before the forecast's first day, including sales older than the
training window: the service loads up to 3 years before it (`HOLIDAY_HISTORY_DAYS`). A day with
no sales at all is taken as closed and teaches nothing, so a holiday the restaurant was closed
on last year (Christmas, at Mykonos Grill) gets no effect. Effects cannot predict a holiday that
behaves differently from earlier years, and a run's `metrics.training.holiday_effects` lists
the effects it applied.

## Backtest

`app.modules.forecasting.service.backtest_models` (or `backtest.run_backtest` on rows already
loaded) runs a 12-week rolling-origin backtest. Origins are a week apart, and the last origin's
14-day horizon ends on the last imported day. At each origin the models are trained only on
sales before it (optionally capped with `training_days`), forecast 14 days, and their P50 is
compared with what sold. The baseline is seasonal naive: each forecast day repeats the same
weekday of the week before the origin. Both are scored on the same item-days, and days outside
import coverage are skipped. Metrics are WAPE, bias and MASE, defined as in the baseline script
below; the result reports whether the model's WAPE beats seasonal naive.

Training dominates the cost (dishes × 3 boosters × origins). Dishes train in parallel threads;
each booster uses one thread and a fixed seed, so results do not depend on the machine's cores.

## Forecast runs

`app.modules.forecasting.service.run_forecast` performs a complete run for a training window:
it backtests, trains on the window, and saves forecasts for the 14 days after the training end.
Each run is a `forecast_runs` row (`db/16_forecasting.sql`) holding the model version, the
XGBoost parameters and boost-round count, the training window, and the backtest and training
metrics as JSON. Its forecasts are `dish_forecasts` rows: one per dish per day with P10, P50,
P90 and `low_confidence`. Both tables carry `restaurant_id`, and a forecast can only belong to
a run of the same restaurant.

The run is committed as `running` before training starts. If anything fails, it is marked
`failed` with the reason in `error`, and no forecasts are kept. Otherwise its backtest goes
through the promotion gate (next section): a promoted run's forecasts, models and `done` status
are committed together, and a run the gate turns down is saved as `rejected`, with its metrics
but no forecasts. The training end must be on or before the last imported day.
`MODEL_VERSION` in `app.modules.forecasting.model` names the model and the XGBoost version;
change it when features, targets or the fallback change meaning.

## Promotion gate and rollback

Added by the model lifecycle spike (#164); the reasoning and sources are in
[model-lifecycle-spike.md](model-lifecycle-spike.md).

- **Live run.** `live_forecast_runs` (`db/24_model_lifecycle.sql`) points each restaurant at
  the run whose forecasts `GET /api/forecast/latest` and the ingredient forecast show. Without a
  row, the latest `done` run is shown.
- **Gate.** `app.modules.forecasting.promotion` never holds back new sales. A run with the live
  run's settings (every normal scheduled run) or a restaurant's first run always goes live. If
  its backtest does not beat seasonal naive, the forecast pages show a "Plan with extra margin"
  notice (`low_confidence` on both forecast APIs). Only a run with **changed settings** can be
  rejected: when its WAPE is worse than the live settings' on the same backtest origins, or its
  P90 coverage (share of item-days that sold at most P90; orders size safety stock from it) is
  more than 5 points lower. The decision and its reason are in `metrics.promotion`.
- **After a rejection** the scheduler retrains straight away with the live run's settings, so
  the restaurant's forecast still covers the next 14 days and the latest sales.
- **Models.** A promoted run's P10/P50/P90 boosters are saved in `forecast_models`, in
  XGBoost's UBJSON format compressed with zlib (about 270 KB per dish). Only the live run and
  the one before it keep their models.
- **Rollback.** `backend/scripts/forecast_rollback.py list --restaurant <id>` shows the runs
  and the live one; `restore --restaurant <id> --run <run id>` forecasts the 14 days after
  the latest imported day and makes the result live, as a new `done` run whose
  `metrics.rollback` names the restored run. It uses the run's saved models when it still has
  them (seconds, no retraining); otherwise it retrains with the run's saved settings
  (minutes). No redeploy either way.

## Scheduled runs

The `ml` container runs the scheduler continuously. It checks every minute and uses UTC:
restaurants with imported Toast sales default to Mondays at 00:00 UTC. An attempt is claimed
in the database before training, and no restaurant can be claimed again for 24 hours, even
when a worker restarts. The worker catches up on the scheduled day after a restart; it does not
replay days missed while it was offline. Failed attempts are logged and retried on the next
scheduled day. The restaurant owner can change the frequency to daily or weekly and choose the
weekly start day in Settings. Changing the schedule does not reset the 24-hour limit.

The training window starts at the earliest confirmed import and ends yesterday UTC, so the
14-day forecast begins today. Imports must cover yesterday, and the 12-origin backtest needs
at least 147 days of history; otherwise the run is recorded as failed rather than presenting
stale forecasts. Archived restaurants are excluded. The backend applies the schema before
serving requests; if the worker starts first it logs the database error and retries.

Compose starts `ml` with the other services. The Render blueprint adds a background worker,
which requires a paid worker plan and shares the backend's database configuration.

`GET /api/forecast/latest` returns the current restaurant's live run, its 14-day
dish forecasts, holiday event names and confidence flags; it returns `null` before a successful
run. The Forecast page keeps the sample ingredient mockup and offers a "View dish forecasts"
button for the real data. The dish view shows the top dishes, a searchable list, and a 7- or
14-day view of the selected POS item. Its chart displays daily P50 bars and line, the P10–P90
band, and holiday markers; a daily table shows the values. Totals are sums of the daily P50
estimates, not quantiles of the total. The displayed training end date makes an older run
identifiable.

## Demo script

`backend/scripts/forecast_demo.py` runs all of the above on a restaurant's imported sales, with
the database running and `DATABASE_URL` in the repository's `.env`. The restaurant id is in
`sync_jobs.restaurant_id`. From `backend/`:

```powershell
# 12-week backtest: WAPE, bias and MASE for the model and seasonal naive, and each origin
python scripts/forecast_demo.py backtest --restaurant <id> --start 2025-12-01 --end 2026-12-03 --rounds 50

# Train on the year before --origin, then print the next 14 days' forecast next to what sold,
# with holidays marked, and the top dishes
python scripts/forecast_demo.py compare --restaurant <id> --origin 2025-11-24 --rounds 50

# A complete run, saved in forecast_runs and dish_forecasts; changed settings face the gate
python scripts/forecast_demo.py run --restaurant <id> --start 2025-12-01 --end 2026-12-03
```

`--rounds` defaults to the model's 300 boosting rounds; 50 trains about six times faster and was
as accurate in our backtests. The backtest takes several minutes, `compare` about a minute.
Totals in `compare` add up all dishes; its P10-P90 column adds each dish's own range, so it is
wider than a range for the total would be. The script prints totals and dish names only.

## Baseline script (`ml/`)

The CSV remains an input to the existing baseline evaluation script only. It is not the source for model training.

From the repository root:

```powershell
python ml\baselines.py ml\data\daily-sales.csv
```

The output reports WAPE, bias, and MASE. Lower WAPE and MASE are better; positive bias means
over-forecasting. A WAPE of `0.2` means 20%. MASE excludes item and forecast-start combinations
whose seasonal training error is zero; `mase_skipped_item_origins` counts those combinations and
`mase_predictions` counts the predictions included. MASE is `null` when none can be included.
WAPE and bias still include all predictions and are `null` when actual sales total zero.

Run the baseline tests from the repository root with pytest installed:

```powershell
python -m pytest ml\test_baselines.py -q
```

The existing CSV baseline evaluation is separate from the database-backed XGBoost training path.
