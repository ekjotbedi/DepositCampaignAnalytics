# Deposit Campaign Analytics

A bank phones clients to sell term deposits. **How many calls is each client worth, and who should be called first?**

This project answers that with SQL, Python, SAS, Power BI and Excel, using 41,188 real campaign records from a Portuguese bank (2008-2010).

## Findings

| Question | Answer | Evidence |
|---|---|---|
| When should we stop calling? | After **six calls** | A cap of six would have saved 11.4% of calls and kept 97.6% of deposits. Calls 1-6 win a deposit 4.8% of the time, later calls 0.9%. |
| Who should be called first? | **Past buyers** | 65.1% convert, against 8.8% of clients who were never contacted before. |
| Which channel works better? | **Cellular** | 14.7% against 5.2% for landline. Part of that is timing: inside the same month the gap is 5.8 points, not 9.5. |

## How it works

1. **Collect and clean** (`src/load.py`): combines the campaign file with the ECB policy rate, removes 12 duplicates, rebuilds the missing year, and stops if any of 6 data checks fails.
2. **Model in SQL** (`sql/`): builds a star schema in SQLite, then analysis views using CTEs and window functions.
3. **Test hypotheses** (`src/hypotheses.py`): chi-square tests, plus a same-month channel comparison.
4. **Predict** (`src/model.py`): logistic regression that ranks clients by likelihood to buy.
5. **Report**: an Excel business case with live formulas, and star-schema files for Power BI.
6. **Cross-check in SAS** (`sas/`): repeats the totals, chi-square test and model in SAS.

## Run it

```bash
pip install -r requirements.txt
python run_all.py
pytest
```

Results go to `outputs/`. To build the dashboard, follow `powerbi/BUILD_GUIDE.md`.

## Design choices

- **Call duration is dropped.** It is only known after the call ends, so using it to choose who to call would leak the answer.
- **The model is tested on the most recent 20% of clients**, not a random sample. AUC is 0.68 that way. A random split would have claimed 0.72.
- **The policy rate is for context, not prediction.** It is the same for every client in a month, so it cannot rank them.

## Limits

- Most of the saving comes from 2008. From June 2009 the bank already made few repeat calls.
- In earlier months the model ranks clients about as well as chance (AUC 0.43 to 0.56), so it needs a pilot before anyone relies on it.
- These are past patterns, not an experiment. The right next step is to test the cap against a control group.
- Cost per call and value per deposit are not in the data. The Excel file uses placeholders for both.

## Data

- Moro, S., Rita, P., & Cortez, P. (2014). *Bank Marketing* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5K306 (CC BY 4.0). File used: `bank-additional-full.csv`.
- European Central Bank, key interest rates, main refinancing operations.
