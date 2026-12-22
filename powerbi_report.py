"""Create an editable Power BI project. Rebuild from the CSV exports."""

from pathlib import Path
import json, hashlib
import pandas as pd

base = Path(__file__).resolve().parent
root = base / "PowerBI"
report = root / "CommerceIQ.Report"
model = root / "CommerceIQ.SemanticModel"
folder = report / "definition"
url = "https://developer.microsoft.com/json-schemas/fabric/"


def put(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def schema(key, v):
    return {"$schema": url + "item/report/definition/" + key + "/" + v + "/schema.json"}


put(
    root / "CommerceIQ.pbip",
    {
        "version": "1.0",
        "artifacts": [{"report": {"path": report.name}}],
        "settings": {"enableAutoRecovery": True},
    },
)
put(
    report / "definition.pbir",
    {"version": "4.0", "datasetReference": {"byPath": {"path": "../" + model.name}}},
)
put(model / "definition.pbism", {"version": "1.0", "settings": {}})
put(folder / "version.json", {**schema("versionMetadata", "1.0.0"), "version": "2.0.0"})
put(
    folder / "report.json",
    {
        **schema("report", "2.0.0"),
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": "5.59",
                "type": "SharedResources",
            }
        },
    },
)
tables = []
specs = {}


def table(file, name, labels, measures):
    df = pd.read_csv(base / "data" / f"{file}.csv")
    df.columns = labels.split("|")
    cols = []
    for i, label in enumerate(df.columns):
        cols.append(
            dict(
                name=label,
                dataType="string" if i == 0 or label == "Status" else "double",
                sourceColumn=label,
                summarizeBy="none",
            )
        )
    # Embed small summary tables so moving the project will not break a local path.
    rows = (
        df.to_json(orient="values", double_precision=10)
        .replace("[", "{")
        .replace("]", "}")
    )
    expression = (
        "#table(type table [" + ", ".join(c["name"] + (" = text" if c["dataType"]=="string" else " = nullable number") for c in cols) + "], " + rows + ")"
    )
    ms = []
    for title, expr, fmt in measures:
        ms.append(
            dict(
                name=title,
                expression=expr,
                formatString={
                    "m": "₹#,##0.00",
                    "p": "0.00%",
                    "n": "#,##0",
                    "r": "0.00",
                    "x": '0.00"x"',
                }[fmt],
            )
        )
    tables.append(
        dict(
            name=name,
            columns=cols,
            measures=ms,
            partitions=[
                dict(
                    name=name,
                    mode="import",
                    source=dict(type="m", expression=expression),
                )
            ],
        )
    )
    specs[name] = (df.columns[0], [m["name"] for m in ms])


table(
    "monthly",
    "Sales",
    "Month|Placed|Kept|Net|PreAd|Active|Acquired|OrderValue|Growth",
    [
        ("Revenue", "SUM(Sales[Net])", "m"),
        ("Orders", "SUM(Sales[Placed])", "n"),
        ("Contribution", "SUM(Sales[PreAd])", "m"),
        ("New buyers", "SUM(Sales[Acquired])", "n"),
        ("Average order", "DIVIDE([Revenue],SUM(Sales[Kept]))", "m"),
        ("Margin", "DIVIDE([Contribution],[Revenue])", "p"),
    ],
)
table(
    "marketing",
    "Ads",
    "Source|Spend|Attributed|Acquired|Ratio|Cost|Net",
    [
        ("After ads", "SUM(Ads[Net])", "m"),
        ("ROAS", "DIVIDE(SUM(Ads[Attributed]),SUM(Ads[Spend]))", "x"),
        ("Acquisition cost", "DIVIDE(SUM(Ads[Spend]),SUM(Ads[Acquired]))", "m"),
        ("Ad spend", "SUM(Ads[Spend])", "m"),
    ],
)
table(
    "segments",
    "Customers",
    "Segment|People|Frequency|Amount|ValueKept",
    [
        ("Buyers", "SUM(Customers[People])", "n"),
        (
            "Spend per buyer",
            "DIVIDE(SUMX(Customers,Customers[People]*Customers[Amount]),[Buyers])",
            "m",
        ),
        (
            "Orders per buyer",
            "DIVIDE(SUMX(Customers,Customers[People]*Customers[Frequency]),[Buyers])",
            "r",
        ),
    ],
)
table(
    "cohorts",
    "Retention",
    "Cohort|Size|M1|M2|M3|M6|M12",
    [
        (
            f"Month {i}",
            f"IF(HASONEVALUE(Retention[Cohort]),MAX(Retention[M{i}])/100)",
            "p",
        )
        for i in (1, 2, 3, 6, 12)
    ],
)
table(
    "inventory",
    "Stock",
    "Product|Available|Lead|Daily|Cover|Threshold|Status",
    [
        ("On hand", "SUM(Stock[Available])", "n"),
        ("Reorder level", "SUM(Stock[Threshold])", "n"),
        ("Days left", "DIVIDE(SUM(Stock[Available]),SUM(Stock[Daily]))", "r"),
        (
            "Alerts",
            "COUNTROWS(FILTER(Stock,Stock[Available]<=Stock[Threshold]))+0",
            "n",
        ),
    ],
)
table(
    "marketplaces",
    "Channels",
    "Channel|Placed|Net|PreAd|Rate|ReturnPct",
    [
        ("Channel sales", "SUM(Channels[Net])", "m"),
        ("Channel margin", "DIVIDE(SUM(Channels[PreAd]),[Channel sales])", "p"),
        ("Channel orders", "SUM(Channels[Placed])", "n"),
        ("Channel contribution", "SUM(Channels[PreAd])", "m"),
    ],
)
table(
    "operations",
    "Delivery",
    "Speed|Sent|Duration|Cases|Rate|Returned|ReturnPct",
    [
        ("Return rate", "DIVIDE(SUM(Delivery[Returned]),SUM(Delivery[Sent]))", "p"),
        ("Ticket rate", "DIVIDE(SUM(Delivery[Cases]),SUM(Delivery[Sent]))", "p"),
        ("Shipped", "SUM(Delivery[Sent])", "n"),
        ("Returns", "SUM(Delivery[Returned])", "n"),
    ],
)
table(
    "forecast",
    "Demand",
    "Product|ShortTerm|LongTerm|Recent",
    [
        ("Next 30 days", "SUM(Demand[ShortTerm])", "n"),
        ("Last 30 days", "SUM(Demand[Recent])", "n"),
        ("Next 90 days", "SUM(Demand[LongTerm])", "n"),
    ],
)
table(
    "test",
    "Errors",
    "Method|Units|Relative",
    [
        ("WAPE", "IF(HASONEVALUE(Errors[Method]),MAX(Errors[Relative])/100)", "p"),
        ("MAE", "IF(HASONEVALUE(Errors[Method]),MAX(Errors[Units]))", "r"),
    ],
)
put(
    model / "model.bim",
    dict(
        name="CommerceIQ",
        compatibilityLevel=1567,
        model=dict(
            culture="en-US", defaultPowerBIDataSourceVersion="powerBI_V3", tables=tables
        ),
    ),
)


def uid(s):
    return hashlib.sha1(s.encode()).hexdigest()[:20]


pages = []


def page(label, t, first, second, extra=None):
    name = uid(label)
    pages.append(name)
    p = folder / "pages" / name
    put(
        p / "page.json",
        {
            **schema("page", "1.4.0"),
            "name": name,
            "displayName": label,
            "displayOption": "FitToPage",
            "width": 1280,
            "height": 720,
        },
    )

    def visual(num, kind, tab, indices, title, x, y, w, h):
        dim, metrics = specs[tab]

        def field(key, is_measure=True):
            obj = {
                "Measure" if is_measure else "Column": {
                    "Expression": {"SourceRef": {"Entity": tab}},
                    "Property": key,
                }
            }
            return {"field": obj, "queryRef": tab + "." + key, "nativeQueryRef": key}

        cat = field(dim, False)
        values = [field(metrics[i]) for i in indices]
        if kind == "tableEx":
            roles = {"Values": {"projections": [cat] + values}}
        elif kind == "card":
            roles = {"Values": {"projections": values}}
        else:
            roles = {"Category": {"projections": [cat]}, "Y": {"projections": values}}
        query = {"queryState": roles}
        if kind == "lineChart":
            query["sortDefinition"] = {
                "sort": [{"field": cat["field"], "direction": "Ascending"}]
            }

        def val(x):
            return {"expr": {"Literal": {"Value": x}}}

        vis = {
            "visualType": kind,
            "query": query,
            "visualContainerObjects": {
                "title": [
                    {
                        "properties": {
                            "show": val("true"),
                            "text": val("'" + title + "'"),
                            "fontSize": val("13D"),
                            "fontColor": {"solid": {"color": val("'#233B50'")}},
                        }
                    }
                ]
            },
        }
        key = uid(label + str(num))
        put(
            p / "visuals" / key / "visual.json",
            {
                **schema("visualContainer", "2.1.0"),
                "name": key,
                "position": dict(x=x, y=y, width=w, height=h, z=num, tabOrder=num),
                "visual": vis,
            },
        )

    for i in range(3):
        visual(i, "card", t, [i], specs[t][1][i], 20 + i * 420, 12, 400, 120)
    visual(
        3,
        "lineChart" if t == "Sales" else "clusteredBarChart",
        t,
        first,
        label + " by " + specs[t][0].lower(),
        20,
        148,
        610,
        300,
    )
    other = extra or t
    visual(
        4,
        "lineChart" if other in ("Sales", "Retention") else "clusteredColumnChart",
        other,
        second,
        " and ".join(specs[other][1][i] for i in second)
        + " by "
        + specs[other][0].lower(),
        650,
        148,
        610,
        300,
    )
    visual(
        5,
        "tableEx",
        t,
        list(range(len(specs[t][1]))),
        "CommerceIQ     /     Simulated data     /     2024 to 2025     /     INR",
        20,
        465,
        1240,
        240,
    )


page("Sales", "Sales", [0, 2], [1, 3])
page("Marketing", "Ads", [0], [1])
page("Customers", "Customers", [0], [0, 2], "Retention")
page("Inventory", "Stock", [0, 1], [2])
page("Marketplaces", "Channels", [0], [1])
page("Delivery", "Delivery", [0], [1])
page("Demand", "Demand", [0, 1], [0], "Errors")
put(
    folder / "pages" / "pages.json",
    {
        **schema("pagesMetadata", "1.0.0"),
        "pageOrder": pages,
        "activePageName": pages[0],
    },
)
print(
    len(pages),
    "pages",
    len(tables),
    "tables",
    sum(len(t["measures"]) for t in tables),
    "measures",
)

