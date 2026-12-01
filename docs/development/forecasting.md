# Forecasting data and baselines

How to prepare the sales data and run the demand-forecasting baselines in `ml/`. Back to the [README](../../README.md).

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

Still to do: explore sales patterns, decide the XGBoost approach, and document the decisions.
XGBoost training and scheduled forecasts are not implemented yet.
