"""Write the Excel business case. Results are live formulas, so changing an
assumption on the first tab updates every figure."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.hypotheses import CALL_CAP

NAVY, GREY = "1F4E79", "595959"
INPUT = PatternFill("solid", fgColor="FFFF00")
HEAD = PatternFill("solid", fgColor=NAVY)
LINE = Border(bottom=Side(style="thin", color="D9D9D9"))
FONT = "Arial"


def put(ws, ref, value, fmt=None, bold=False, color="000000", fill=None, size=10, wrap=False):
    c = ws[ref]
    c.value = value
    c.font = Font(name=FONT, bold=bold, color=color, size=size)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    c.alignment = Alignment(vertical="top" if wrap else "center", wrap_text=wrap)
    return c


def header(ws, row, labels, formats):
    for i, label in enumerate(labels, 1):
        c = put(ws, f"{get_column_letter(i)}{row}", label, bold=True, color="FFFFFF", fill=HEAD)
        c.alignment = Alignment(wrap_text=True, vertical="center",
                                horizontal="right" if formats[i - 1] else "left")
    ws.row_dimensions[row].height = 32


def table(ws, title, note, df, labels, formats, widths):
    put(ws, "A1", title, bold=True, size=14, color=NAVY)
    put(ws, "A2", note, color=GREY)
    header(ws, 4, labels, formats)
    for r, row in enumerate(df.itertuples(index=False), 5):
        for c, (v, f) in enumerate(zip(row, formats), 1):
            put(ws, f"{get_column_letter(c)}{r}", None if pd.isna(v) else v, f).border = LINE
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False


def build_workbook(con, path):
    wb = Workbook()
    bc, sc = wb.active, wb.create_sheet("Cap Scenarios")
    bc.title = "Business Case"
    cd, sg, mo = (wb.create_sheet(n) for n in ("Call Data", "Segments", "Monthly"))

    # --- Data tabs -----------------------------------------------------------
    calls = pd.read_sql("SELECT call_number, calls_placed, deposits FROM v_call_attempts", con)
    table(cd, "Calls placed and deposits won, by call number",
          "Source: v_call_attempts. Row n counts every nth call the campaign placed.",
          calls, ["Call number", "Calls placed", "Deposits won"],
          ["0", "#,##0", "#,##0"], [14, 14, 14])
    last = 4 + len(calls)

    seg = pd.read_sql("""SELECT dimension, segment, clients, deposits, conversion
                         FROM v_segment_performance ORDER BY dimension, rank_in_dimension""", con)
    table(sg, "Conversion by client segment", "Source: v_segment_performance.",
          seg, ["Dimension", "Segment", "Clients", "Deposits", "Conversion"],
          [None, None, "#,##0", "#,##0", "0.0%"], [20, 18, 12, 12, 12])
    for r in range(5, 5 + len(seg)):
        sg[f"E{r}"] = f"=D{r}/C{r}"

    month = pd.read_sql("""SELECT substr(month_start, 1, 7), policy_rate / 100, clients, calls,
                           deposits, conversion FROM v_month_performance ORDER BY month_start""", con)
    table(mo, "Monthly performance", "Source: v_month_performance. Months with no calls are absent.",
          month, ["Month", "ECB policy rate", "Clients", "Calls", "Deposits", "Conversion"],
          [None, "0.00%", "#,##0", "#,##0", "#,##0", "0.0%"], [12, 14, 12, 12, 12, 12])
    for r in range(5, 5 + len(month)):
        mo[f"F{r}"] = f"=E{r}/C{r}"

    # --- Scenario tab --------------------------------------------------------
    put(sc, "A1", "What happens if calling stops after n calls?", bold=True, size=14, color=NAVY)
    put(sc, "A2", "Assumes every deposit won after the cap is lost, which is the cautious case.", color=GREY)
    header(sc, 4, ["Maximum calls per client", "Calls placed", "Deposits won",
                   "Net contribution ($)", "Change vs no cap ($)"], ["0"] * 5)
    nums, pl, dep = (f"'Call Data'!${c}$5:${c}${last}" for c in "ABC")
    for r, cap in enumerate(range(1, 13), 5):
        put(sc, f"A{r}", cap, "0")
        put(sc, f"B{r}", f'=SUMIFS({pl},{nums},"<="&A{r})', "#,##0")
        put(sc, f"C{r}", f'=SUMIFS({dep},{nums},"<="&A{r})', "#,##0")
    put(sc, "A17", "No cap").alignment = Alignment(horizontal="right")
    put(sc, "B17", f"=SUM({pl})", "#,##0")
    put(sc, "C17", f"=SUM({dep})", "#,##0")
    for r in range(5, 18):
        put(sc, f"D{r}", f"=C{r}*'Business Case'!$B$6-B{r}*'Business Case'!$B$5", "$#,##0;($#,##0);-")
        put(sc, f"E{r}", f"=D{r}-$D$17", "$#,##0;($#,##0);-")
        for c in "ABCDE":
            sc[f"{c}{r}"].border = LINE
    for c, w in zip("ABCDE", (18, 14, 14, 18, 18)):
        sc.column_dimensions[c].width = w
    sc.sheet_view.showGridLines = False
    ch = BarChart()
    ch.title, ch.height, ch.width = "Gain over no cap ($), for caps of 3 to 12 calls", 9, 18
    ch.add_data(Reference(sc, min_col=5, min_row=7, max_row=16), titles_from_data=False)
    ch.set_categories(Reference(sc, min_col=1, min_row=7, max_row=16))
    ch.legend, ch.roundedCorners, ch.gapWidth = None, False, 50
    ch.x_axis.title, ch.x_axis.delete, ch.y_axis.delete = "Maximum calls per client", False, False
    ch.x_axis.tickLblPos = "low"
    ch.title.overlay = ch.x_axis.title.overlay = False
    ch.y_axis.number_format = "$#,##0"
    ch.series[0].graphicalProperties.solidFill = NAVY
    ch.series[0].invertIfNegative = False
    sc.add_chart(ch, "G4")

    # --- Business case tab ---------------------------------------------------
    put(bc, "A1", "Deposit campaign: how many calls are worth making?", bold=True, size=14, color=NAVY)
    put(bc, "A2", "Change the yellow cells. Everything else is calculated.", color=GREY)
    put(bc, "A4", "Assumptions", bold=True, color=NAVY)
    for r, (label, val, fmt, why) in enumerate([
            ("Cost per call ($)", 5, "$#,##0.00", "Illustrative. Not in the data: replace with the real agent cost."),
            ("Value per deposit ($)", 250, "$#,##0.00", "Illustrative. Not in the data: replace with the real margin."),
            ("Maximum calls per client", CALL_CAP, "0", "Scenario lever, 1 to 12.")], 5):
        put(bc, f"A{r}", label)
        put(bc, f"B{r}", val, fmt, color="0000FF", fill=INPUT)
        put(bc, f"C{r}", why, color=GREY).alignment = Alignment(indent=1)

    put(bc, "A9", "Result of the cap", bold=True, color=NAVY)
    pick = "INDEX('Cap Scenarios'!${0}$5:${0}$16,MATCH($B$7,'Cap Scenarios'!$A$5:$A$16,0))"
    b, c, d = (pick.format(x) for x in "BCD")
    for r, (label, f, fmt) in enumerate([
            ("Calls saved", f"='Cap Scenarios'!B17-{b}", "#,##0"),
            ("Calls saved (% of all calls)", "=B10/'Cap Scenarios'!B17", "0.0%"),
            ("Deposits given up", f"='Cap Scenarios'!C17-{c}", "#,##0"),
            ("Deposits kept (% of all deposits)", "=1-B12/'Cap Scenarios'!C17", "0.0%"),
            ("Calls needed per deposit after the cap", '=IF(B12=0,"n/a",B10/B12)', "#,##0"),
            ("Change in net contribution ($)", f"={d}-'Cap Scenarios'!D17", "$#,##0;($#,##0);-"),
            ("Best cap under these assumptions",
             "=INDEX('Cap Scenarios'!A5:A17,MATCH(MAX('Cap Scenarios'!D5:D17),'Cap Scenarios'!D5:D17,0))", "0")], 10):
        put(bc, f"A{r}", label).border = LINE
        put(bc, f"B{r}", f, fmt, bold=True).border = LINE
        bc[f"B{r}"].alignment = Alignment(horizontal="right")

    put(bc, "A18", "Recommendations", bold=True, color=NAVY)
    put(bc, "A23", "Risks to check first", bold=True, color=NAVY)
    text = {
        19: "1. Stop at six calls. Later calls almost never win a deposit.",
        20: "2. Call past buyers first. They convert far more often than anyone else.",
        21: "3. Prefer cellular. It still leads after comparing inside the same month, though by less.",
        24: "Most of the savings come from 2008. From June 2009 the bank already made few repeat calls.",
        25: "The data is from one Portuguese bank in 2008-2010, so rates will differ in Canada today.",
        26: "These are past patterns, not an experiment. Pilot the cap against a control group before rollout.",
    }
    for r, t in text.items():
        put(bc, f"A{r}", t)
    for col, w in zip("ABC", (42, 16, 64)):
        bc.column_dimensions[col].width = w
    bc.sheet_view.showGridLines = False
    for ws in wb:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(path)
