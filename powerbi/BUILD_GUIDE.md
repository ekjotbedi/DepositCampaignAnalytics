# Dashboard build guide

Power BI Desktop is free on Windows. The input files are in `outputs/powerbi`.

## 1. Load the data
Home > Get data > Text/CSV. Load `fact_contact`, `dim_month`, `call_attempts` and `model_gains`.
Set `month_start` to Date in both tables, and `policy_rate` to Decimal number.

## 2. Link the tables
In Model view, drag `dim_month[month_start]` onto `fact_contact[month_start]`.
It should be one-to-many, with the filter running from `dim_month` to `fact_contact`.
Delete any other link that Power BI created by itself.

## 3. Add the what-if slider
Modeling > New parameter > Numeric range. Name it `Call Cap`: whole number, 1 to 12, step 1, default 6.

## 4. Add the measures
Copy each one from `measures.dax`. Format the rates as percentages with one decimal.

## 5. Build the page
Apply `theme.json` from View > Themes > Browse for themes, then place:

| Position | Visual | Fields |
|---|---|---|
| Top row | 4 cards | Clients, Calls, Deposits, Conversion Rate |
| Middle left | Line and clustered column chart | Month on X, Clients as columns, Conversion Rate as the line |
| Middle right | Column chart | `call_attempts[call_number]` on X (filter to 12 or less), `deposit_rate` on Y |
| Bottom left | Bar chart | Job by Conversion Rate, sorted high to low |
| Bottom right | Call Cap slider and 2 cards | Calls Saved %, Deposits Kept % |
| Left edge | Slicers | Channel, age band, previous outcome |

Make each chart title say the finding, for example "After the sixth call, deposits are rare".

## 6. Check it
With no filters and the slider on 6, the cards should read:

| Card | Value |
|---|---|
| Clients | 41,176 |
| Calls | 105,735 |
| Deposits | 4,639 |
| Conversion Rate | 11.3% |
| Calls Saved % | 11.4% |
| Deposits Kept % | 97.6% |

Save it as `powerbi/deposit_campaign.pbix` and add a screenshot to the main README.
