-- A view is a saved question. Recreate views on every run.
DROP VIEW IF EXISTS monthly;
CREATE VIEW monthly AS
WITH totals AS (
 SELECT month AS Month, count(*) AS Orders, sum(status='Kept') AS Kept,
 sum(revenue) AS Revenue, sum(contribution) AS Contribution,
 count(distinct case when status='Kept' then customer end) AS Buyers,
 sum(first_buy) AS NewBuyers FROM orders GROUP BY month)
SELECT *, Revenue/Kept AS AOV, 100*(Revenue/lag(Revenue) OVER(ORDER BY Month)-1) AS GrowthPct
FROM totals ORDER BY Month;

-- Group both sides first to prevent repeating daily ad costs for every order.
DROP VIEW IF EXISTS marketing;
CREATE VIEW marketing AS
WITH a AS (SELECT source,sum(spend) AS Spend FROM spend GROUP BY source),
b AS (SELECT source,sum(revenue) AS Revenue,sum(contribution) AS Contribution,
sum(first_buy) AS NewBuyers FROM orders GROUP BY source)
SELECT source,Spend,Revenue,NewBuyers,Revenue/Spend AS ROAS,
1.0*Spend/nullif(NewBuyers,0) AS CAC,Contribution-Spend AS AfterAds
FROM a JOIN b USING(source) ORDER BY ROAS DESC;

DROP VIEW IF EXISTS marketplaces;
CREATE VIEW marketplaces AS
SELECT channel,count(*) AS Orders,sum(revenue) AS Revenue,sum(contribution) AS Contribution,
100*sum(contribution)/sum(revenue) AS MarginPct,
100.0*sum(status='Returned')/sum(status!='Cancelled') AS ReturnPct
FROM orders GROUP BY channel ORDER BY Revenue DESC;

DROP VIEW IF EXISTS operations;
CREATE VIEW operations AS
SELECT CASE WHEN days<=5 THEN 'On time' ELSE 'Late' END AS Delivery,
count(*) AS Shipped,avg(days) AS AvgDays,sum(ticket) AS Tickets,
100*avg(ticket) AS TicketPct,sum(status='Returned') AS Returns,
100*avg(status='Returned') AS ReturnPct
FROM orders WHERE status!='Cancelled' GROUP BY Delivery;

DROP VIEW IF EXISTS rfm;
CREATE VIEW rfm AS
WITH buyers AS (
SELECT customer,cast(julianday((SELECT max(day) FROM orders))-julianday(max(day)) AS integer) AS Recency,
count(*) AS Frequency,sum(revenue) AS Monetary,sum(contribution) AS ObservedValue
FROM orders WHERE status='Kept' GROUP BY customer)
SELECT *, CASE WHEN Recency>180 THEN 'Inactive'
WHEN Frequency>=4 AND Monetary>=2500 AND Recency<=90 THEN 'Champions'
WHEN Frequency>=3 THEN 'Regular'
WHEN Frequency=1 THEN 'Single purchase' ELSE 'Occasional' END AS Segment FROM buyers;
