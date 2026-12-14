# Data Quality Report

Source: `data/raw/expenses_raw.csv` - **740** rows in, **723** rows out (17 removed = 14 duplicates + 3 missing-amount rows).

| Issue found | Rows | Rule | Action |
|---|---:|---|---|
| Duplicate rows (exact, double export) | 14 | R2 | Removed (kept first) |
| Dates in non-ISO formats (dd-mm-yyyy, dd/mm/yyyy, dd Mon yyyy, yyyy/mm/dd) | 217 | R3 | Parsed with explicit day-first formats - no guessing |
| Amounts stored as text (Rs., ₹, thousands commas) | 17 | R4 | Symbols stripped, cast to number |
| Missing amount | 3 | R4 | Dropped (cannot be inferred) - true value ₹4,740.06 |
| Sign errors (EXPENSE negative) | 4 | R5 | EXPENSE forced +ve, REFUND forced -ve |
| Category case/typo (Grocries, SHOPPING, food & dining ...) | 34 | R6 | Normalised to 12 canonical names |
| Blank / 'Uncategorised' category | 37 | R6 | 31 inferred from merchant; 6 left 'Uncategorised' |
| Missing payment mode | 12 | R7 | Set to 'Unknown' |
| Large one-off purchases | 4 | R8 | Flagged (is_outlier=1) and KEPT |
| Refund rows / orphan refunds | 18 / 0 | R5 | All refunds trace to an earlier purchase at the same merchant |

## Design decisions

* **Cash basis:** a transaction belongs to the month of its date. Rent paid on 31 Jan for February is January spend. This is documented, tested (T6c) and is why Jan/May/Aug look over budget (see insights).
* **Refunds** are negative rows in the same category; *Net spend = SUM(amount)*. Gross = expenses only.
* **Outliers are flagged, never deleted.** Rule: amount > Q3 + 3xIQR of its category **and** >= 2x the category median. The first version (IQR only) wrongly flagged 4 normal electricity bills; the median guard fixed it (test T10b).
* **Dates:** parsed with explicit formats, day-first (Indian convention). Month-end timestamps cannot drift because only the *date* is kept.

## Residual data loss (honest accounting)

* 3 rows had no amount and cannot be repaired. Because this dataset is self-generated, their true value is known: **₹4,740.06** (about 1.1% of true spend), so reported net spend is slightly understated. With real bank data these rows would be traced back to the statement.
* 5 amounts were exported as whole rupees (e.g. `₹349`) - the paise are already gone in the source (total drift +₹0.24).
* 6 cash payments have no merchant or category and stay `Uncategorised` (₹1,850.00, 0.4% of spend).

![Issues](../charts/09_data_quality.png)