# Calculation notes

## 3. Follow one order

Open data/orders.csv. One row represents one order with one product and possibly several units. Order 2 sold one body lotion through D2C. Facebook brought the customer. Channel means where they paid. Source means how they arrived.

* A 10% discount on ₹499 gives ₹449.10 revenue.
* Subtract ₹210 product cost, ₹13.473 platform fee and ₹45 shipping. Round at the end to get ₹180.63 contribution before ads.
* Order 1 was returned. Its revenue is zero. We assume the item can be sold again, so the loss is ₹90 for two shipping trips. A cancellation costs zero in this model.
* Contribution excludes fixed overhead, payroll and taxes. It cannot tell us net profit.

## 4. Read build.py from top to bottom

1. The seed 42 makes random draws repeatable. We give October and November extra orders. A higher late-return probability is deliberately built in. These assumptions explain patterns you see later.
2. Pandas loads raw.csv as a table. Remove 200 identical copies, trim whitespace and set aside 40 invalid rows in rejected.csv. A missing buyer, invalid date or negative quantity needs investigation. Never guess a replacement. Check that 150,200 minus 200 minus 40 equals 149,960. A conflicting duplicate ID would fail the uniqueness check.
3. Merge each order with one catalog product. A duplicate product in the catalog could multiply sales. The many-to-one check prevents that. Only 132,699 orders were kept. The first kept order for each customer gets first_buy. Same-day ties use the original order sequence.
4. SQLite stores orders, catalog and daily ad spend. GROUP BY creates one result per group. SUM adds values. CASE applies a rule. LAG reads the previous month. Monthly growth divides current by previous revenue and subtracts one. January 2024 has no previous month. AOV divides revenue by kept orders.
5. A cohort groups customers by first kept purchase. Of 4,293 January buyers, 6.52% bought again in February. Count distinct buyers, even if someone ordered twice. A blank is a future period. RFM measures days since last purchase, purchase count and total spend. The segment rules in SQL are adjustable assumptions. ObservedValue counts kept-order contribution only. Estimating lifetime value would need a time horizon, retention assumptions and return costs.
6. For inventory, divide stock by average daily shipped units. Serum has 220 units and ships about 34.79 per day. That is 6.32 days of supply against a ten-day lead time. Check incoming orders immediately. The reorder threshold adds three safety days. The stock figure is a snapshot.
7. For forecasting, hide the final 30 days, predict from earlier dates and compare with actual units. Mean absolute error averages the size of misses across product-days. WAPE divides total absolute misses by total actual units. The 28-day mean scored 34.44% versus 38.92% for repeating the previous week. Refit on the latest 28 days to project 30 and 90 days. One test window gives limited evidence, especially for seasonal sales. Test several windows before relying on it.
8. The weekly report shows orders fell 2.08% while revenue grew 3%. Investigate order size and the share of kept orders. This comparison alone cannot establish the reason.

## 5. Explain the marketing decision

Open data/marketing.csv. Search generated ₹6.74 per ad rupee. Facebook generated ₹2.60, yet its contribution after ads was negative ₹391,992.86. Revenue alone ignores variable costs. Check attribution and test a small budget shift, measuring contribution after ads. The simulation assigns one source per order and credits acquisition to the first kept purchase. CAC here includes media spend only. No budget change was actually made.

Why aggregate before joining? If ₹100 daily spend matches ten orders, summing after joining would report ₹1,000. The marketing view totals spend and sales separately by source first. Organic has no spend row and is excluded from paid comparisons.

