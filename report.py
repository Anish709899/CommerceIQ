"""Build a self-contained dashboard from exported tables."""

from pathlib import Path
import pandas as pd
import json


def read(name):
    return pd.read_csv("data/" + name + ".csv")


def page(pages, title, question, table, metric, note, extra=None):
    def rows(name):
        return json.loads(read(name).to_json(orient="records"))

    pages.append(
        [title, question, rows(table), metric, note, rows(extra) if extra else []]
    )


def build_dashboard():
    """Read the latest exported data each time the dashboard is rebuilt."""
    pages = []
    r = read("rfm")
    segments = (
        r.groupby("Segment")
        .agg(
            Buyers=("customer", "size"),
            AvgOrders=("Frequency", "mean"),
            AvgSpend=("Monetary", "mean"),
            AvgKeptContribution=("ObservedValue", "mean"),
        )
        .reset_index()
        .round(2)
    )
    segments.to_csv("data/segments.csv", index=False)

    page(
        pages,
        "Overview",
        "How are sales changing?",
        "monthly",
        "Revenue",
        "Orders include cancellations. Revenue counts only purchases customers kept. The weekly comparison uses the final two seven-day periods.",
        "weekly",
    )
    page(
        pages,
        "Marketing",
        "Which ads cover their costs?",
        "marketing",
        "AfterAds",
        "AfterAds deducts product costs, fees, shipping and advertising. Investigate negative values before increasing spend. Organic traffic is excluded.",
    )
    page(
        pages,
        "Customers",
        "Who comes back?",
        "segments",
        "Buyers",
        "The second table groups buyers by first purchase month. M1 shows the percentage buying again the next calendar month. A dash means the month has not happened yet.",
        "cohorts",
    )
    page(
        pages,
        "Inventory",
        "Which products need attention?",
        "inventory",
        "Cover days",
        "Compare days of stock with supplier lead time plus three buffer days. Check inbound shipments before ordering.",
    )
    page(
        pages,
        "Marketplaces",
        "Where do we earn the most per rupee?",
        "marketplaces",
        "MarginPct",
        "Margin measures contribution before advertising as a percentage of revenue. Compare it with revenue using the selector.",
    )
    page(
        pages,
        "Delivery",
        "Are late orders returned more often?",
        "operations",
        "ReturnPct",
        "Late means more than five days. Cancelled orders are excluded. The simulation assigns higher return risk to late deliveries.",
    )
    page(
        pages,
        "Forecast",
        "How many units might ship next?",
        "forecast",
        "Next 30 days",
        "Daily demand uses the last 28 days. The second table compares errors on the final 30 days of 2025. Lower is better.",
        "test",
    )
    Path("Dashboard.html").write_text(
        Path("template.html")
        .read_text(encoding="utf-8-sig")
        .replace("DATA_HERE", json.dumps(pages)),
        encoding="utf-8",
    )


if __name__ == "__main__":
    import os

    os.chdir(Path(__file__).resolve().parent)
    build_dashboard()
