"""Run after build.py to refresh the workbook."""

from pathlib import Path
import os, sqlite3
import pandas as pd
import xlsxwriter

os.chdir(Path(__file__).resolve().parent)
db = sqlite3.connect("commerce.db")
book = xlsxwriter.Workbook("CommerceIQ.xlsx")
navy = "#233B50"
blue = "#336B87"


def style(**kw):
    return book.add_format(
        dict(
            font_name="Helvetica Neue",
            font_size=10,
            font_color=navy,
            valign="vcenter",
            **{},
        )
        | kw
    )


title = style(font_size=14, bold=True, bottom=1, bottom_color="#B6CDD9")
head = style(bg_color="#E4EDF2", bold=True, align="center")
note = style(italic=True, font_color=blue)
risk = style(bg_color="#FFE4DC", font_color="#942700", bold=True)
money = '"₹"#,##0.00;[Red]("₹"#,##0.00);0'
formats = {
    k: style(num_format=v, align="right")
    for k, v in zip("nmprdx", ["#,##0", money, "0.00%", "0.00", "mmm yyyy", '0.00"x"'])
}


def sheet(name, label, width=8):
    s = book.add_worksheet(name)
    s.hide_gridlines(2)
    s.set_landscape()
    s.fit_to_pages(1, 1)
    s.set_margins(0.25, 0.25, 0.25, 0.25)
    s.set_column(0, 0, 2)
    s.set_column(1, width, 19)
    s.set_column(1, 1, 24)
    s.set_default_row(14)
    s.set_row(1, 23)
    for c in range(1, width + 1):
        s.write_blank(1, c, None, title)
    s.write("B2", label, title)
    s.write("B3", name, note)
    if name != "Overview":
        s.freeze_panes(5, 2)
    return s


def header(s, row, labels):
    s.write_row(row - 1, 1, labels.split("|"), head)


def data(s, row, values, types):
    for col, (v, t) in enumerate(zip(values, types), 1):
        if pd.isna(v):
            continue
        f = formats.get(t, style())
        s.write(row - 1, col, v, f)


def csv(key):
    return pd.read_csv("data/" + key + ".csv").itertuples(index=False, name=None)


def chart(s, anchor, source, end, col, label, kind="column", width=485):
    c = book.add_chart({"type": kind})
    series = dict(
        categories=[source, 5, 1, end - 1, 1],
        values=[source, 5, col, end - 1, col],
        fill={"color": blue},
        line={"color": blue, "width": 2},
    )
    c.add_series(series)
    c.set_title({"name": label, "name_font": {"size": 11, "color": navy}})
    c.set_legend({"none": True})
    c.set_y_axis(
        {
            "num_format": "0.0%" if "margin" in label else "#,##0",
            "major_gridlines": {"visible": False},
        }
    )
    c.set_x_axis(
        {
            "label_position": "low",
            **({"num_format": "mmm yy", "interval_unit": 4} if kind == "line" else {}),
        }
    )
    c.set_size({"width": width, "height": 235})
    c.set_chartarea({"border": {"none": True}})
    s.insert_chart(anchor, c)


o = sheet(
    "Overview", "CommerceIQ retail performance from January 2024 to December 2025"
)
o.set_tab_color(navy)
o.write(
    "B5",
    "Simulated Indian skincare sales. Contribution excludes advertising, taxes and fixed overhead.",
    note,
)
header(
    o, 7, "Orders|Kept orders|Revenue|Contribution|Unique buyers|Average order|Margin"
)
data(o, 8, ["=Monthly!" + x + "30" for x in "CDEFGHI"], "nnmmnmp")
s = sheet("Monthly", "Sales and customer acquisition by month")
header(
    s,
    5,
    "Month|Orders|Kept orders|Revenue|Contribution|New buyers|Average order|Margin|Growth",
)
s.set_column("J:J", 16)
for i, (month, n, k, r, c, b, new, *_) in enumerate(csv("monthly"), 6):
    data(
        s,
        i,
        [
            pd.Timestamp(month + "-01").to_pydatetime(),
            n,
            k,
            r,
            c,
            new,
            f'=IFERROR(E{i}/D{i},"n.a.")',
            f'=IFERROR(F{i}/E{i},"n.a.")',
            None if i == 6 else f'=IFERROR(E{i}/E{i-1}-1,"n.a.")',
        ],
        "dnnmmnmpp",
    )
data(
    s,
    30,
    ["Full period"]
    + [f"=SUM({x}6:{x}29)" for x in "CDEFG"]
    + ['=IFERROR(E30/D30,"n.a.")', '=IFERROR(F30/E30,"n.a.")'],
    "tnnmmnmp",
)
s.write(
    "B32", "New buyers count once, in the month of their first kept purchase.", note
)
chart(o, "B10", "Monthly", 29, 4, "Monthly revenue in rupees", "line", 510)
s = sheet("Channels", "Marketplace sales and contribution before advertising")
header(s, 5, "Channel|Orders|Revenue|Contribution|Margin|Return rate")
for i, (ch, n, r, c, _, ret) in enumerate(csv("marketplaces"), 6):
    data(s, i, [ch, n, r, c, f'=IFERROR(E{i}/D{i},"n.a.")', ret / 100], "tnmmpp")
chart(o, "F10", "Channels", 9, 5, "Contribution margin by sales channel")
s = sheet("Marketing", "Paid acquisition and contribution after advertising")
header(s, 5, "Source|Ad spend|Revenue|New buyers|Before ads|ROAS|CAC|After ads")
for i, (src, sp, r, n, *_) in enumerate(csv("marketing"), 6):
    pre = db.execute(
        "select round(sum(contribution),2) from orders where source=?", (src,)
    ).fetchone()[0]
    data(
        s,
        i,
        [
            src,
            sp,
            r,
            n,
            pre,
            f'=IFERROR(D{i}/C{i},"n.a.")',
            f'=IFERROR(C{i}/E{i},"n.a.")',
            f"=F{i}-C{i}",
        ],
        "tmmnmxmm",
    )
s.conditional_format(
    "I6:I8", {"type": "cell", "criteria": "<", "value": 0, "format": risk}
)
s.write(
    "B10",
    "ROAS is attributed revenue per rupee spent. CAC is media spend per new buyer. Organic orders are excluded.",
    note,
)
chart(s, "B12", "Marketing", 8, 8, "Contribution after ads in rupees")
s = sheet("Inventory", "Stock available on 31 December 2025")
header(s, 5, "Product|Stock units|Lead days|Units per day|Days left|Reorder at|Action")
s.write("B16", "Buffer days", head)
s.write("C16", 3, style(bg_color="#FFDE87", align="center"))
s.data_validation(
    "C16",
    {
        "validate": "integer",
        "criteria": "between",
        "minimum": 0,
        "maximum": 60,
        "ignore_blank": False,
    },
)
for i, (p, q, l, *_) in enumerate(csv("inventory"), 6):
    daily = db.execute(
        "select sum(units)/28.0 from orders where product=? and status!='Cancelled' and day>='2025-12-04'",
        (p,),
    ).fetchone()[0]
    data(
        s,
        i,
        [
            p,
            q,
            l,
            daily,
            f'=IFERROR(C{i}/E{i},"n.a.")',
            f'=IF(COUNT($C$16)=0,"Missing",ROUNDUP(E{i}*(D{i}+$C$16),0))',
            f'=IF(G{i}="Missing","Missing",IF(C{i}<=G{i},"Review","Hold"))',
        ],
        "tnnrrnt",
    )
s.conditional_format(
    "H6:H13",
    {"type": "text", "criteria": "containing", "value": "Review", "format": risk},
)
s.write(
    "B18",
    "Review means stock may run out before the next delivery plus the buffer. Check pending shipments first.",
    note,
)
s.write(
    "B19",
    "Daily demand uses shipped units from 4 to 31 December, including later returns.",
    note,
)
header(o, 24, "Weekly metric|25 to 31 Dec 2025|18 to 24 Dec 2025|Change")
for i, (k, a, b, _) in enumerate(csv("weekly"), 25):
    data(
        o, i, [k, a, b, f'=IFERROR(C{i}/D{i}-1,"n.a.")'], "tnnp" if i == 25 else "tmmp"
    )
o.write("F24", "Stock alerts", head)
o.write(
    "G24",
    '=IF(COUNT(Inventory!C16)=0,"Missing",COUNTIF(Inventory!H6:H13,"Review"))',
    formats["n"],
)
o.write("F25", "After ads", head)
o.write("G25", "=E8-SUM(Marketing!C6:C8)", formats["m"])
o.write(
    "B30",
    "The weekly figures compare two seven-day periods. The stock alert count uses the buffer on Inventory.",
    note,
)
o.write(
    "B31",
    "Source: CommerceIQ simulated orders, catalog and advertising spend. All amounts are in Indian rupees.",
    note,
)
for key, name, label, cols, types in [
    (
        "cohorts",
        "Retention",
        "Share of each first-purchase group that bought again",
        "First month|Buyers|Month 1|Month 2|Month 3|Month 6|Month 12",
        "dnppppp",
    ),
    (
        "segments",
        "Customers",
        "Customer groups by purchase history",
        "Segment|Buyers|Orders per buyer|Spend per buyer|Kept contribution",
        "tnrmm",
    ),
    (
        "operations",
        "Delivery",
        "Delivery time and customer outcomes",
        "Delivery|Shipped|Average days|Tickets|Ticket rate|Returns|Return rate",
        "tnrnpnp",
    ),
    (
        "forecast",
        "Demand",
        "Projected shipments in units from 1 January 2026",
        "Product|Next 30 days|Next 90 days|Last 30 days",
        "tnnn",
    ),
]:
    s = sheet(name, label)
    header(s, 5, cols)
    for i, row in enumerate(csv(key), 6):
        values = list(row)
        if key == "cohorts":
            values[0] = pd.Timestamp(values[0] + "-01").to_pydatetime()
            values[2:] = [v / 100 for v in values[2:]]
        if key == "operations":
            values[4] = f'=IFERROR(E{i}/C{i},"n.a.")'
            values[6] = f'=IFERROR(G{i}/C{i},"n.a.")'
        data(s, i, values, types)
    if key == "cohorts":
        s.conditional_format(
            "D6:H29",
            {"type": "2_color_scale", "min_color": "#FFFFFF", "max_color": "#83BCD1"},
        )
        s.write("B31", "Blank cells are months outside the observation window.", note)
    if key == "forecast":
        header(s, 16, "Forecast method|MAE in units|WAPE")
        for i, (method, mae, wape) in enumerate(csv("test"), 17):
            data(s, i, [method, mae, wape / 100], "trp")
        s.write(
            "B20",
            "The final 30 days were held out for testing. Lower errors are better. The projections use the 28-day average.",
            note,
        )
book.close()
db.close()
