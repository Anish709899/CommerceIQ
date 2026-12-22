"""Run with python build.py. All records are simulated."""

import os, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from report import build_dashboard


def main():
    """Regenerate the six analysis steps and publish the weekly report."""
    os.chdir(Path(__file__).resolve().parent)
    out = Path("data")
    out.mkdir(exist_ok=True)
    rng = np.random.default_rng(42)
    n = 150000
    days = pd.date_range("2024-01-01", "2025-12-31")
    products = [
        "Serum",
        "Cleanser",
        "SPF 50",
        "Toner",
        "Night cream",
        "Lip balm",
        "Face mask",
        "Body lotion",
    ]
    catalog = pd.DataFrame(
        dict(
            product=products,
            price=[699, 349, 549, 449, 799, 199, 399, 499],
            cost=[260, 140, 200, 160, 315, 80, 155, 210],
            lead=[10, 7, 12, 8, 9, 5, 8, 10],
            stock=[220, 950, 350, 480, 210, 700, 950, 380],
        )
    )
    channels = ["Amazon", "Flipkart", "D2C", "Myntra"]
    ads = ["Search", "Instagram", "Facebook", "Organic"]
    # 1. One order contains a single product, sometimes multiple units.
    weights = (1 + np.arange(len(days)) / 1800) * np.where(
        days.month.isin([10, 11]), 1.35, 1
    )
    dates = pd.DatetimeIndex(
        rng.choice(days, n, p=weights / weights.sum())
    ).sort_values()
    channel = rng.choice(channels, n, p=[0.38, 0.27, 0.23, 0.12])
    delivery = rng.integers(2, 8, n) + (channel == "Flipkart")
    status = np.where(
        rng.random(n) < 0.04,
        "Cancelled",
        np.where(rng.random(n) < 0.045 + 0.09 * (delivery > 5), "Returned", "Kept"),
    )
    raw = pd.DataFrame(
        dict(
            id=np.arange(1, n + 1),
            day=dates.strftime("%Y-%m-%d"),
            customer=rng.integers(1, 60001, n),
            channel=channel,
            source=rng.choice(ads, n, p=[0.31, 0.24, 0.12, 0.33]),
            product=rng.choice(products, n),
            units=rng.choice([1, 2, 3], n, p=[0.7, 0.24, 0.06]),
            discount=rng.choice([0, 10, 20], n),
            status=status,
            days=np.where(status == "Cancelled", 0, delivery),
            ticket=rng.random(n) < np.where(delivery > 5, 0.18, 0.04),
        )
    )
    raw.loc[:49, "channel"] = raw.loc[:49, "channel"] + " "
    raw.loc[50:69, "customer"] = np.nan
    raw.loc[70:79, "units"] = -1
    raw.loc[80:89, "day"] = "invalid"
    pd.concat([raw, raw.tail(200)]).to_csv(out / "raw.csv", index=False)
    # 2. Clean and quarantine. Preserve the original export.
    r = pd.read_csv(out / "raw.csv")
    d = r.drop_duplicates().copy()
    d.channel = d.channel.str.strip()
    bad = (
        d.customer.isna()
        | (d.units <= 0)
        | pd.to_datetime(d.day, errors="coerce").isna()
    )
    d[bad].to_csv(out / "rejected.csv", index=False)
    d = d[~bad].merge(catalog[["product", "price", "cost"]], validate="many_to_one")
    d.customer = d.customer.astype(int)
    # first_buy depends on chronological order, even if an export arrives unsorted.
    d = d.sort_values(["day", "id"]).reset_index(drop=True)
    if not d.status.isin(["Kept", "Returned", "Cancelled"]).all():
        raise ValueError("Check the order status labels before calculating sales.")
    if not d.discount.between(0, 100).all():
        raise ValueError("Discount must be a percentage from 0 through 100.")
    assert d.id.is_unique and len(d) == n - bad.sum() and d.channel.isin(channels).all()
    # 3. Returned goods are restockable. Charge two shipping legs on returns.
    d["revenue"] = np.where(
        d.status == "Kept", d.units * d.price * (100 - d.discount) / 100, 0
    ).round(2)
    fee = d.channel.map(dict(zip(channels, [0.16, 0.18, 0.03, 0.20])))
    d["contribution"] = (
        d.revenue * (1 - fee)
        - d.cost * d.units * (d.status == "Kept")
        - d.status.map({"Kept": 45, "Returned": 90, "Cancelled": 0})
    ).round(2)
    d["month"] = d.day.str[:7]
    d["first_buy"] = (d.status == "Kept") & ~d.customer.where(
        d.status == "Kept"
    ).duplicated()
    spend = pd.MultiIndex.from_product(
        [days.strftime("%Y-%m-%d"), ads[:3]], names=["day", "source"]
    ).to_frame(index=False)
    spend["spend"] = rng.integers(3500, 6500, len(spend))
    # 4. Save data and run SQL views.
    db = sqlite3.connect("commerce.db")
    for name, t in dict(orders=d, spend=spend, catalog=catalog).items():
        t.to_csv(out / f"{name}.csv", index=False)
        t.to_sql(name, db, index=False, if_exists="replace")
    db.executescript(Path("analysis.sql").read_text(encoding="utf-8-sig"))

    def query(q):
        return pd.read_sql_query(q, db)

    def save(name, t):
        t = t.round(2)
        t.to_csv(out / f"{name}.csv", index=False)
        return t

    tables = {
        v: save(v, query("select * from " + v))
        for v in ["monthly", "marketing", "marketplaces", "operations", "rfm"]
    }
    assert abs(tables["monthly"].Revenue.sum() - d.revenue.sum()) < 0.01
    assert d.first_buy.sum() == len(tables["rfm"])
    # 5. A cohort groups customers by their first kept purchase month.
    k = d[d.status == "Kept"].copy()
    k["first"] = k.groupby("customer").month.transform("min")
    counts = k.groupby(["first", "month"]).customer.nunique().unstack(fill_value=0)
    co = pd.DataFrame({"Cohort": counts.index, "Buyers": np.diag(counts)})
    for age in [1, 2, 3, 6, 12]:
        co.loc[: len(co) - age - 1, f"M{age} %"] = (
            100 * np.diag(counts, age) / np.diag(counts)[:-age]
        )
    save("cohorts", co)
    # 6. Compare a 28-day average with repeating the latest week.
    daily = (
        d[d.status != "Cancelled"]
        .groupby(["day", "product"])
        .units.sum()
        .unstack(fill_value=0)
    )
    daily = daily.reindex(days.strftime("%Y-%m-%d"), fill_value=0)[products]
    train = daily.iloc[:-30]
    test = daily.iloc[-30:].to_numpy()

    def score(pred):
        err = np.abs(test - pred)
        return [err.mean(), 100 * err.sum() / test.sum()]

    scores = save(
        "test",
        pd.DataFrame(
            [
                ["28-day mean", *score(train.tail(28).mean().to_numpy())],
                ["Last week", *score(np.resize(train.tail(7).to_numpy(), test.shape))],
            ],
            columns=["Method", "MAE", "WAPE %"],
        ),
    )
    rate = daily.tail(28).mean().to_numpy()
    stock = catalog[["product", "stock", "lead"]].copy()
    stock["Daily units"] = rate
    stock["Cover days"] = stock.stock / rate
    stock["Reorder at"] = np.ceil(rate * (stock.lead + 3)).astype(int)
    stock["Action"] = np.where(stock.stock <= stock["Reorder at"], "Review", "Hold")
    save("inventory", stock)
    forecast = save(
        "forecast",
        pd.DataFrame(
            {
                "Product": products,
                "Next 30 days": np.rint(rate * 30).astype(int),
                "Next 90 days": np.rint(rate * 90).astype(int),
                "Last 30 days": test.sum(axis=0),
            }
        ),
    )
    # 7. Rolling weekly comparison relative to the latest order date.
    end = pd.Timestamp(d.day.max())
    age = (end - pd.to_datetime(d.day)).dt.days
    weekly = (
        d[age < 14]
        .groupby(age[age < 14] // 7)
        .agg(
            Orders=("id", "size"),
            Revenue=("revenue", "sum"),
            Contribution=("contribution", "sum"),
        )
    )
    weekly = weekly.T
    weekly.columns = ["Latest 7 days", "Previous 7 days"]
    weekly["Change %"] = 100 * (weekly.iloc[:, 0] / weekly.iloc[:, 1] - 1)
    save("weekly", weekly.rename_axis("Metric").reset_index())
    print(
        len(r),
        len(d),
        len(k),
        k.customer.nunique(),
        d.revenue.sum(),
        d.contribution.sum(),
        spend.spend.sum(),
    )
    for v in ["marketplaces", "marketing", "operations"]:
        print(tables[v].to_string(index=False))
    print(scores, stock, weekly, sep="\n")
    db.close()
    build_dashboard()


if __name__ == "__main__":
    main()
