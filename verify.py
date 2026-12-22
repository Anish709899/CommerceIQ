"""Independent checks for the supplied demonstration data."""

import sqlite3
from pathlib import Path
import pandas as pd

db = sqlite3.connect("commerce.db")


def one(sql):
    return db.execute(sql).fetchone()[0]


assert one("select count(distinct id) from orders") == 149960
assert one("select contribution from orders where id=2") == 180.63
assert one("select sum(NewBuyers) from monthly") == 53517
assert one("select round(sum(Revenue),2) from marketplaces") == 80155123.90
assert one("select sum(Spend) from marketing") == one("select sum(spend) from spend")
assert one("select sum(Shipped) from operations") == one(
    "select count(*) from orders where status!='Cancelled'"
)
assert len(pd.read_csv("data/rejected.csv")) == 40
assert pd.read_csv("data/cohorts.csv")["M1 %"].isna().sum() == 1
assert "DATA_HERE" not in Path("Dashboard.html").read_text(encoding="utf8")
print("All nine checks passed.")
db.close()
