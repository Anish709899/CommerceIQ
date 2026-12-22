# CommerceIQ
E-commerce analytics for a fictional Indian skincare retailer across four sales channels, January 2024 to December 2025.

[Power BI report](PowerBI/CommerceIQ.pbix) · [Excel workbook](CommerceIQ.xlsx) · [SQL queries](analysis.sql) · [Analysis notebook](Learn.ipynb)

![Excel overview with monthly revenue and contribution margin by channel](overview.png)

## Which ads covered their costs?

Facebook earned ₹2.60 in attributed revenue per rupee of advertising but lost ₹3.92 lakh after product costs, shipping, fees and ads. Search generated ₹48 lakh in contribution after ads. A useful next step would be a controlled budget test that measures contribution per additional rupee.

| Question | Result | Evidence |
|---|---|---|
| Which channel led on sales? | Amazon generated ₹3.05 crore. D2C had the highest contribution margin at 45.56%. | [Channels](data/marketplaces.csv) |
| Which products need attention? | Four products fell below their reorder thresholds with a three-day buffer. | [Inventory](data/inventory.csv) |
| Which forecast performed better? | The 28-day mean achieved 34.44% WAPE versus 38.92% for repeating the previous week. | [Holdout results](data/test.csv) |

All records are simulated. The results describe the simulation. No real campaign changes or savings are claimed.

## How to explore

Download the PBIX and open it in Power BI Desktop for seven report pages. The report embeds summary data. In Excel, change Inventory C16 to test how the stock buffer affects alerts. For a browser-only tour, download [Dashboard.html](Dashboard.html) and open it locally.

## Reproduce the analysis

Tested with Python 3.13. Run from the repository root in a fresh copy. These commands regenerate the demonstration data and outputs.

```bash
python -m pip install -r requirements.txt
python build.py
python verify.py
python excel_report.py
python powerbi_report.py
```

The Excel generator uses XlsxWriter. Open the workbook in Excel to recalculate formulas. The Power BI generator rebuilds the editable PBIP project. Open it in Desktop, refresh and save a PBIX copy to update the standalone file.

## Method

Python cleaned 150,200 input rows, removed 200 duplicates and isolated 40 invalid rows. SQLite groups orders and spending separately to avoid counting advertising costs multiple times. The final dataset has 149,960 orders, including 132,699 kept purchases and 53,517 distinct buyers.

Read the [calculation notes](Method.md) for assumptions, examples and limitations.
