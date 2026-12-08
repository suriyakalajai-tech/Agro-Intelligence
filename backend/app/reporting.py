from __future__ import annotations

import csv
import io
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Any

REQUIRED_COLUMNS = {
    "market_id": str, "country": str, "region": str, "city": str, "crop": str,
    "latitude": float, "longitude": float, "supply_tonnes": float,
    "demand_tonnes": float, "price_usd_tonne": float,
}
TEXT_COLUMNS = {"market_id", "country", "region", "city", "crop"}
NUMERIC_COLUMNS = set(REQUIRED_COLUMNS) - TEXT_COLUMNS
DATE_FORMAT = "%d-%b-%Y"


class DataValidationError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _clean_text(value: Any) -> str:
    if value is None or str(value).strip() == "":
        return "Not Specified"
    return str(value).strip()


def validate_market_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate and normalize records before any report calculation/rendering."""
    errors: list[str] = []
    if not records:
        return {"records": [], "errors": [], "warnings": [], "row_count": 0, "duplicate_count": 0}
    columns = set(records[0])
    missing = sorted(set(REQUIRED_COLUMNS) - columns)
    if missing:
        errors.append("Missing required columns: " + ", ".join(missing))
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    duplicate_count = 0
    warnings: list[str] = []
    for index, raw in enumerate(records, start=2):
        row: dict[str, Any] = {}
        for field, kind in REQUIRED_COLUMNS.items():
            value = raw.get(field)
            if kind is str:
                row[field] = _clean_text(value)
            else:
                if value is None or str(value).strip() == "":
                    errors.append(f"Row {index}: {field} is blank; numeric values cannot be silently replaced.")
                    continue
                try:
                    number = float(value)
                    if not math.isfinite(number):
                        raise ValueError()
                    row[field] = number
                except (TypeError, ValueError):
                    errors.append(f"Row {index}: {field} must be a finite number.")
        if errors and any(f"Row {index}:" in e for e in errors):
            continue
        if row.get("market_id") in seen:
            duplicate_count += 1
            continue
        seen.add(row["market_id"])
        if not (-90 <= row["latitude"] <= 90 and -180 <= row["longitude"] <= 180):
            errors.append(f"Row {index}: latitude/longitude are outside valid geographic bounds.")
            continue
        if any(row[field] < 0 for field in ("supply_tonnes", "demand_tonnes", "price_usd_tonne")):
            errors.append(f"Row {index}: supply, demand and price cannot be negative.")
            continue
        if row["market_id"] == "Not Specified":
            errors.append(f"Row {index}: market_id is required.")
            continue
        normalized.append(row)
    if duplicate_count:
        warnings.append(f"Removed {duplicate_count} duplicate rows using market_id.")
    return {"records": normalized, "errors": errors, "warnings": warnings,
            "row_count": len(normalized), "duplicate_count": duplicate_count}


def parse_market_csv(raw: bytes) -> dict[str, Any]:
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise DataValidationError(["CSV has no header row."])
        missing = sorted(set(REQUIRED_COLUMNS) - set(reader.fieldnames))
        if missing:
            raise DataValidationError(["Missing required columns: " + ", ".join(missing)])
        return validate_market_records(list(reader))
    except UnicodeDecodeError as exc:
        raise DataValidationError(["CSV must be UTF-8 encoded."]) from exc


def build_market_report(records: list[dict[str, Any]], *, start_date: str | None = None,
                        end_date: str | None = None, filters: dict[str, Any] | None = None,
                        source: str = "Bundled market dataset", status: str = "DRAFT",
                        organization: str = "AGRO Intelligence", confidentiality: str = "INTERNAL USE ONLY") -> dict[str, Any]:
    checked = validate_market_records(records)
    if checked["errors"]:
        raise DataValidationError(checked["errors"])
    rows = checked["records"]
    filters = filters or {}
    for field in ("country", "region", "city", "crop", "market_id"):
        selected = filters.get(field)
        if selected:
            rows = [row for row in rows if str(row[field]).casefold() == str(selected).casefold()]
    for label, value in (("start_date", start_date), ("end_date", end_date)):
        if value:
            try:
                datetime.strptime(value, DATE_FORMAT)
            except ValueError as exc:
                raise DataValidationError([f"{label} must use DD-MMM-YYYY, for example 07-Dec-2026."]) from exc
    if start_date and end_date and datetime.strptime(start_date, DATE_FORMAT) > datetime.strptime(end_date, DATE_FORMAT):
        raise DataValidationError(["start_date must not be later than end_date."])
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    supply = sum(r["supply_tonnes"] for r in rows)
    demand = sum(r["demand_tonnes"] for r in rows)
    surplus = sum(max(0.0, r["supply_tonnes"] - r["demand_tonnes"]) for r in rows)
    shortage = sum(max(0.0, r["demand_tonnes"] - r["supply_tonnes"]) for r in rows)
    avg_price = sum(r["price_usd_tonne"] for r in rows) / len(rows) if rows else None
    countries = len({r["country"] for r in rows})
    crops = len({r["crop"] for r in rows})
    summary = ([
        f"Dataset contains {len(rows)} unique market records across {countries} countries.",
        f"Recorded supply totals {supply:,.1f} tonnes against demand of {demand:,.1f} tonnes.",
        f"Market-level positive balances total {surplus:,.1f} tonnes; negative balances total {shortage:,.1f} tonnes.",
        f"Average listed price is USD {avg_price:,.2f} per tonne." if avg_price is not None else "No price observations are available.",
        "All bundled records are illustrative; do not interpret them as live market quotations."
    ] if rows else ["No activity recorded for the selected criteria."])
    return {
        "title": "Global Agricultural Market Report", "organization": organization,
        "period": {"start": start_date or "Not Specified", "end": end_date or "Not Specified"},
        "filters": filters, "confidentiality": confidentiality, "status": status,
        "generated_at": now.isoformat(), "timezone": "Asia/Kolkata (IST)",
        "source": source, "data_quality": "DEMO / ILLUSTRATIVE" if source.lower().find("demo") >= 0 or source.lower().find("bundled") >= 0 else "USER-SUPPLIED — VALIDATED",
        "validation": {"rows_accepted": checked["row_count"], "duplicates_removed": checked["duplicate_count"], "warnings": checked["warnings"]},
        "executive_summary": summary,
        "kpis": [
            {"label": "Markets", "value": len(rows), "unit": "records", "comparison": "N/A", "target_status": "Not configured"},
            {"label": "Countries", "value": countries, "unit": "countries", "comparison": "N/A", "target_status": "Not configured"},
            {"label": "Total supply", "value": round(supply, 2), "unit": "tonnes", "comparison": "N/A", "target_status": "Not configured"},
            {"label": "Total demand", "value": round(demand, 2), "unit": "tonnes", "comparison": "N/A", "target_status": "Not configured"},
            {"label": "Average price", "value": round(avg_price, 2) if avg_price is not None else None, "unit": "USD/tonne", "comparison": "N/A", "target_status": "Not configured"},
        ],
        "visual_analysis": {
            "supply_demand": [{"market": r["city"], "supply": r["supply_tonnes"], "demand": r["demand_tonnes"]} for r in rows[:20]],
            "balance_by_crop": [{"crop": crop, "balance_tonnes": round(sum(r["supply_tonnes"]-r["demand_tonnes"] for r in rows if r["crop"] == crop), 2)} for crop in sorted({r["crop"] for r in rows})]
        },
        "detail_table": rows,
        "footnotes": ["Calculations are deterministic sums and arithmetic means over accepted unique records.",
                      "No previous-period comparison or target was supplied; those fields are marked N/A.",
                      "Market balances are not proof of transferable surplus or unmet demand."],
        "page_numbering": "PDF renderer supplies Page X of Y."
    }


def render_market_pdf(report: dict[str, Any]) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                    PageBreak, KeepTogether, LongTable)
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase import pdfmetrics

    buffer = io.BytesIO()
    page = landscape(A4)
    doc = SimpleDocTemplate(buffer, pagesize=page, rightMargin=14*mm, leftMargin=14*mm,
                            topMargin=15*mm, bottomMargin=17*mm, title=report["title"])
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, leading=22, alignment=TA_LEFT, textColor=colors.HexColor("#183b2a"), spaceAfter=5))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=colors.HexColor("#245b40"), keepWithNext=True, spaceBefore=10, spaceAfter=6))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontName="Helvetica", fontSize=9, leading=13, spaceAfter=3))
    styles.add(ParagraphStyle(name="Foot", parent=styles["BodyText"], fontName="Helvetica", fontSize=8, leading=10, textColor=colors.HexColor("#68746c")))
    styles.add(ParagraphStyle(name="Cell", parent=styles["BodyText"], fontName="Helvetica", fontSize=7.5, leading=9))
    story = [Paragraph(report["title"], styles["ReportTitle"]),
             Paragraph(f'{report["organization"]} &nbsp; | &nbsp; {report["confidentiality"]} &nbsp; | &nbsp; {report["status"]}', styles["BodySmall"]),
             Paragraph(f'Reporting period: {report["period"]["start"]} to {report["period"]["end"]}', styles["BodySmall"]),
             Paragraph("Active filters: " + (", ".join(f"{k}: {v}" for k,v in report["filters"].items()) or "None"), styles["BodySmall"]),
             Paragraph("Executive summary", styles["Section"])]
    for bullet in report["executive_summary"]:
        story.append(Paragraph("• " + bullet, styles["BodySmall"]))
    if not report["detail_table"]:
        story.append(Spacer(1, 8))
        story.append(Paragraph("NO ACTIVITY — No activity recorded for the selected criteria.", styles["BodySmall"]))
    story.append(Paragraph("Key performance indicators", styles["Section"]))
    kdata = [[Paragraph("<b>Metric</b>", styles["Cell"]), Paragraph("<b>Value</b>", styles["Cell"]), Paragraph("<b>Comparison</b>", styles["Cell"]), Paragraph("<b>Target status</b>", styles["Cell"])]]
    for k in report["kpis"]:
        v = "N/A" if k["value"] is None else f'{k["value"]:,.2f}' if isinstance(k["value"], float) else f'{k["value"]:,}'
        kdata.append([k["label"], v + " " + k["unit"], k["comparison"], k["target_status"]])
    kt = Table(kdata, colWidths=[48*mm,48*mm,42*mm,45*mm], repeatRows=1)
    kt.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e9f0eb")),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#d7dfd9")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("ALIGN",(1,1),(-1,-1),"RIGHT"),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story += [kt, Paragraph("Visual analysis", styles["Section"])]
    if report["visual_analysis"]["supply_demand"]:
        from reportlab.graphics.shapes import Drawing, String
        from reportlab.graphics.charts.barcharts import HorizontalBarChart
        sample = report["visual_analysis"]["supply_demand"][:8]
        drawing = Drawing(245*mm, 72*mm)
        chart = HorizontalBarChart()
        chart.x = 35*mm; chart.y = 8*mm; chart.width = 185*mm; chart.height = 55*mm
        chart.data = [[x["supply"] for x in sample], [x["demand"] for x in sample]]
        chart.categoryAxis.categoryNames = [x["market"][:18] for x in sample]
        chart.categoryAxis.labels.fontName = "Helvetica"
        chart.categoryAxis.labels.fontSize = 7
        chart.valueAxis.valueMin = 0
        chart.valueAxis.labels.fontName = "Helvetica"
        chart.valueAxis.labels.fontSize = 7
        chart.bars[0].fillColor = colors.HexColor("#287a52")
        chart.bars[1].fillColor = colors.HexColor("#c58b45")
        chart.groupSpacing = 5
        chart.barSpacing = 2
        drawing.add(chart)
        story.append(drawing)
        story.append(Paragraph("Supply (green) and demand (gold), tonnes. Bar axes start at zero.", styles["Foot"]))
    chartrows = [["Market", "Supply (t)", "Demand (t)"]]
    chartrows += [[x["market"], f'{x["supply"]:,.1f}', f'{x["demand"]:,.1f}'] for x in report["visual_analysis"]["supply_demand"]]
    ct = LongTable(chartrows, colWidths=[75*mm,45*mm,45*mm], repeatRows=1, splitByRow=1)
    ct.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e9f0eb")),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#d7dfd9")),("ALIGN",(1,1),(-1,-1),"RIGHT"),("FONTSIZE",(0,0),(-1,-1),8),("VALIGN",(0,0),(-1,-1),"TOP")]))
    story += [ct, Paragraph("Granular data table", styles["Section"])]
    cols = ["Market ID","Country","Region","City","Crop","Supply (t)","Demand (t)","Price USD/t"]
    data = [cols]
    for r in report["detail_table"]:
        data.append([r["market_id"],r["country"],r["region"],r["city"],r["crop"],f'{r["supply_tonnes"]:,.1f}',f'{r["demand_tonnes"]:,.1f}',f'{r["price_usd_tonne"]:,.2f}'])
    table = LongTable(data, colWidths=[22*mm,27*mm,25*mm,28*mm,20*mm,25*mm,25*mm,25*mm], repeatRows=1, splitByRow=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e9f0eb")),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#d7dfd9")),("ALIGN",(5,1),(-1,-1),"RIGHT"),("VALIGN",(0,0),(-1,-1),"TOP"),("FONTSIZE",(0,0),(-1,-1),7.5),("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))
    story += [table, Paragraph("Footnotes and audit", styles["Section"])]
    for note in report["footnotes"]:
        story.append(Paragraph("• " + note, styles["Foot"]))
    story.append(Paragraph(f'Source: {report["source"]} | Generated: {report["generated_at"]} ({report["timezone"]}) | Data quality: {report["data_quality"]} | Duplicates removed: {report["validation"]["duplicates_removed"]}', styles["Foot"]))
    class NumberedCanvas(__import__("reportlab.pdfgen.canvas", fromlist=["Canvas"]).Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states = []
        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()
        def save(self):
            total = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self.saveState()
                self.setFont("Helvetica", 8)
                self.setFillColor(colors.HexColor("#68746c"))
                self.drawString(14*mm, 9*mm, report["confidentiality"])
                self.drawRightString(page[0]-14*mm, 9*mm, f"Page {self._pageNumber} of {total}")
                self.restoreState()
                super().showPage()
            super().save()
    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
