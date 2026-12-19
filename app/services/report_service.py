"""Create PDF (ReportLab + Matplotlib) and Excel (OpenPyXL) reports."""
import io
from datetime import datetime
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")          # draw charts into memory, no window needed
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate, Spacer,  # noqa: E402
                                Table, TableStyle)

INDIGO = colors.HexColor("#4f46e5")
LIGHT = colors.HexColor("#eef2ff")


def safe_text(value):
    """The built-in PDF fonts only know Latin letters; replace anything else."""
    text = "-" if value is None else str(value)
    return escape(text.encode("latin-1", "replace").decode("latin-1"))


def money(currency, value):
    return "-" if value is None else f"{currency} {value:,.2f}"


# ---------------------------------------------------------- PDF charts ----
def _figure_to_image(fig, width_cm):
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buffer.seek(0)
    image = Image(buffer)
    ratio = image.imageHeight / image.imageWidth
    image.drawWidth = width_cm * cm
    image.drawHeight = width_cm * cm * ratio
    return image


def monthly_chart(monthly, forecast, width_cm=17):
    labels = [m["month"] for m in monthly]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.plot(range(len(labels)), [m["revenue"] for m in monthly], marker="o",
            color="#4f46e5", label="Revenue")
    all_labels = list(labels)
    if forecast:
        start = len(labels) - 1
        ax.plot([start] + list(range(len(labels), len(labels) + len(forecast["labels"]))),
                [monthly[-1]["revenue"]] + forecast["values"],
                marker="o", linestyle="--", color="#f59e0b", label="Forecast")
        all_labels += forecast["labels"]
    step = max(1, len(all_labels) // 10)
    ax.set_xticks(range(0, len(all_labels), step))
    ax.set_xticklabels(all_labels[::step], rotation=45, ha="right", fontsize=8)
    ax.set_title("Monthly revenue", fontsize=11)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return _figure_to_image(fig, width_cm)


def bar_chart(items, title, width_cm=8.2):
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    names = [i["name"][:18] for i in items][::-1]
    ax.barh(names, [i["revenue"] for i in items][::-1], color="#06b6d4")
    ax.set_title(title, fontsize=10)
    ax.tick_params(labelsize=8)
    ax.grid(axis="x", alpha=0.3)
    return _figure_to_image(fig, width_cm)


# ------------------------------------------------------------------ PDF ----
def _table(rows, col_widths, header=True):
    table = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, LIGHT]),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), INDIGO),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    table.setStyle(TableStyle(style))
    return table


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.2 * cm, "InsightIQ - AI-Powered Business Intelligence")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


def create_pdf_report(path, ctx):
    """ctx keys: dataset_name, kpis, forecast, insights, cleaning, currency."""
    kpis, currency = ctx["kpis"], ctx["currency"]
    styles = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=styles["Title"], textColor=INDIGO, fontSize=22)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=INDIGO, spaceBefore=10)
    body = ParagraphStyle("B", parent=styles["BodyText"], fontSize=9.5, leading=13)

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title="InsightIQ Business Report", author="InsightIQ")
    story = [
        Paragraph("InsightIQ Business Report", title),
        Paragraph(f"Dataset: <b>{safe_text(ctx['dataset_name'])}</b><br/>"
                  f"Period: {kpis['date_start']} to {kpis['date_end']}<br/>"
                  f"Generated: {datetime.now():%d %b %Y, %H:%M}", body),
        Spacer(1, 10),
        Paragraph("Key performance indicators", h2),
    ]

    kpi_rows = [
        ["Total revenue", money(currency, kpis["total_revenue"])],
        ["Total profit", money(currency, kpis["total_profit"])],
        ["Profit margin", "-" if kpis["profit_margin_pct"] is None
         else f"{kpis['profit_margin_pct']}%"],
        ["Total orders", f"{kpis['total_orders']:,}"],
        ["Average order value", money(currency, kpis["average_order_value"])],
        ["Latest month", f"{kpis['latest_month']}: "
         f"{money(currency, kpis['latest_month_revenue'])}"],
        ["Month-over-month growth", "-" if kpis["mom_growth_pct"] is None
         else f"{kpis['mom_growth_pct']}%"],
    ]
    story.append(_table(kpi_rows, [6 * cm, 11 * cm], header=False))

    story += [Paragraph("Trends", h2), monthly_chart(kpis["monthly"], ctx["forecast"])]
    if kpis["top_products"] and kpis["top_categories"]:
        side_by_side = [[bar_chart(kpis["top_products"], "Top products by revenue"),
                         bar_chart(kpis["top_categories"], "Top categories by revenue")]]
        story += [Spacer(1, 6), Table(side_by_side, colWidths=[8.6 * cm, 8.6 * cm])]

    for heading, key in [("Top products", "top_products"),
                         ("Top categories", "top_categories"),
                         ("Regions", "top_regions")]:
        if kpis[key]:
            rows = [["Name", "Revenue", "Share"]]
            for item in kpis[key]:
                rows.append([safe_text(item["name"]), money(currency, item["revenue"]),
                             f"{item['share_pct']}%"])
            story += [Paragraph(heading, h2), _table(rows, [8 * cm, 6 * cm, 3 * cm])]

    story.append(Paragraph("Business insights", h2))
    for line in ctx["insights"]["insights"]:
        story.append(Paragraph("&bull; " + safe_text(line), body))
    story.append(Paragraph("Recommendations", h2))
    for line in ctx["insights"]["recommendations"]:
        story.append(Paragraph("&bull; " + safe_text(line), body))

    if ctx["cleaning"]:
        c = ctx["cleaning"]
        story += [Paragraph("Data quality summary", h2), Paragraph(
            f"Rows before cleaning: {c['rows_before']:,}. Rows after cleaning: "
            f"{c['rows_after']:,}. Duplicate rows removed: {c['duplicates_removed']:,}. "
            f"Rows dropped (missing date/revenue): {c['rows_dropped_missing_critical']:,}.",
            body)]
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)


# ---------------------------------------------------------------- Excel ----
def _style_sheet(worksheet):
    header_fill = PatternFill("solid", fgColor="4F46E5")
    for cell in worksheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
    for column in worksheet.columns:
        longest = max(len(str(cell.value)) if cell.value is not None else 0
                      for cell in column[:200])
        worksheet.column_dimensions[column[0].column_letter].width = min(max(longest + 2, 10), 50)
    worksheet.freeze_panes = "A2"


def create_excel_report(path, ctx):
    """ctx keys: dataset_name, kpis, insights, cleaning_log, cleaned_df, currency."""
    kpis = ctx["kpis"]
    summary = pd.DataFrame([
        ("Dataset", ctx["dataset_name"]),
        ("Period", f"{kpis['date_start']} to {kpis['date_end']}"),
        (f"Total revenue ({ctx['currency']})", kpis["total_revenue"]),
        (f"Total profit ({ctx['currency']})", kpis["total_profit"]),
        ("Profit margin %", kpis["profit_margin_pct"]),
        ("Total orders", kpis["total_orders"]),
        (f"Average order value ({ctx['currency']})", kpis["average_order_value"]),
        ("Latest month", kpis["latest_month"]),
        ("Month-over-month growth %", kpis["mom_growth_pct"]),
    ], columns=["Metric", "Value"])

    notes = [("Insight", t) for t in ctx["insights"]["insights"]] + \
            [("Recommendation", t) for t in ctx["insights"]["recommendations"]]
    notes_frame = pd.DataFrame(notes, columns=["Type", "Text"])

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False)
        notes_frame.to_excel(writer, sheet_name="Insights", index=False)
        if kpis["monthly"]:
            pd.DataFrame(kpis["monthly"]).to_excel(writer, sheet_name="Monthly", index=False)
        if kpis["yearly"]:
            pd.DataFrame(kpis["yearly"]).to_excel(writer, sheet_name="Yearly", index=False)
        for sheet, key in [("Top Products", "top_products"),
                           ("Top Categories", "top_categories"),
                           ("Regions", "top_regions")]:
            if kpis[key]:
                pd.DataFrame(kpis[key]).to_excel(writer, sheet_name=sheet, index=False)
        if ctx["cleaning_log"]:
            pd.DataFrame(ctx["cleaning_log"]).to_excel(writer, sheet_name="Cleaning Log",
                                                       index=False)
        ctx["cleaned_df"].head(100_000).to_excel(writer, sheet_name="Cleaned Data",
                                                 index=False)
        for worksheet in writer.book.worksheets:
            _style_sheet(worksheet)
