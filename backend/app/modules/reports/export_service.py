"""Centralized, permission-aware CSV and XLSX report export service."""
from __future__ import annotations

import csv
import io
import json
from datetime import date
from typing import Any

from fastapi import HTTPException, Request
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from xml.sax.saxutils import escape
from sqlalchemy.orm import Session

from app.modules.audit.service import audit_service
from app.modules.reports import service as report_service
from app.modules.users.user import User

EXPORT_PAGE_SIZE = 500
MAX_EXPORT_RECORDS = 20_000
SUPPORTED_FORMATS = {"csv", "xlsx", "pdf"}
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _cell_value(value: Any) -> Any:
    """Convert nested values to text and neutralize spreadsheet formulas."""
    if value is None:
        return None
    if isinstance(value, (dict, list, tuple, set)):
        value = json.dumps(value, ensure_ascii=False, default=str)
    if isinstance(value, str):
        # A leading apostrophe forces Excel/LibreOffice to treat formula-like
        # user content as text. Preserve the original value otherwise.
        if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + value
    return value


def _collect_records(
    db: Session,
    current_user: User,
    *,
    report_type: str,
    start_date: date | None,
    end_date: date | None,
    status: str | None,
    scope: str,
    skip: int,
    limit: int,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if scope == "page":
        result = report_service.get_detailed_report(
            db=db, current_user=current_user, report_type=report_type,
            start_date=start_date, end_date=end_date, status=status,
            skip=skip, limit=limit,
        )
        return result.get("records", [])

    offset = 0
    while True:
        result = report_service.get_detailed_report(
            db=db, current_user=current_user, report_type=report_type,
            start_date=start_date, end_date=end_date, status=status,
            skip=offset, limit=EXPORT_PAGE_SIZE,
        )
        page_records = result.get("records", [])
        records.extend(page_records)
        total = int(result.get("total", 0))
        if not page_records or len(records) >= total:
            break
        if len(records) >= MAX_EXPORT_RECORDS:
            raise HTTPException(
                status_code=413,
                detail=f"Export exceeds the {MAX_EXPORT_RECORDS} record safety limit. Apply filters and retry.",
            )
        offset += len(page_records)
    return records


def _build_csv(records: list[dict[str, Any]]) -> bytes:
    columns: list[str] = []
    for record in records:
        for key in record:
            if key not in columns:
                columns.append(key)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    if columns:
        writer.writeheader()
        for record in records:
            writer.writerow({key: _cell_value(record.get(key)) for key in columns})
    return output.getvalue().encode("utf-8-sig")


def _build_xlsx(report_type: str, records: list[dict[str, Any]]) -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = report_type[:31] or "Report"

    columns: list[str] = []
    for record in records:
        for key in record:
            if key not in columns:
                columns.append(key)

    if columns:
        worksheet.append(columns)
        for cell in worksheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(fill_type="solid", fgColor="1F4E78")
            cell.alignment = Alignment(vertical="center")
        for record in records:
            worksheet.append([_cell_value(record.get(column)) for column in columns])
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for index, column in enumerate(columns, start=1):
            sample_lengths = [len(str(worksheet.cell(row, index).value or "")) for row in range(1, min(worksheet.max_row, 101) + 1)]
            worksheet.column_dimensions[get_column_letter(index)].width = min(max(max(sample_lengths, default=10) + 2, 12), 42)
    else:
        worksheet.append(["No records found"])

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _build_pdf(report_type: str, records: list[dict[str, Any]], filters: dict[str, Any]) -> bytes:
    """Render a readable, multi-page PDF report with repeated table headers."""
    buffer = io.BytesIO()
    page_size = landscape(A4)
    document = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        rightMargin=10 * mm,
        leftMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"{report_type.title()} Report",
        author="IOFT CRM",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=16, leading=20, alignment=TA_LEFT, spaceAfter=5,
    )
    meta_style = ParagraphStyle(
        "ReportMeta", parent=styles["Normal"], fontSize=8, leading=11,
        textColor=colors.HexColor("#475569"), spaceAfter=3,
    )
    cell_style = ParagraphStyle(
        "ReportCell", parent=styles["Normal"], fontName="Helvetica",
        fontSize=6.5, leading=8, wordWrap="CJK",
    )
    header_style = ParagraphStyle(
        "ReportHeader", parent=cell_style, fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    columns: list[str] = []
    for record in records:
        for key in record:
            if key not in columns:
                columns.append(key)

    def pdf_text(value: Any) -> str:
        # Built-in ReportLab Helvetica fonts cover Latin-1. Replace unsupported
        # glyphs safely so a non-Latin value cannot fail the entire export.
        return str(value).encode("latin-1", errors="replace").decode("latin-1")

    story = [
        Paragraph(escape(pdf_text(report_type.replace("_", " ").title())) + " Report", title_style),
        Paragraph(f"Generated: {date.today().isoformat()} | Records: {len(records)}", meta_style),
    ]
    active_filters = [f"{key.replace('_', ' ').title()}: {value}" for key, value in filters.items() if value is not None]
    if active_filters:
        story.append(Paragraph("Filters: " + escape(pdf_text(" | ".join(active_filters))), meta_style))
    story.append(Spacer(1, 5 * mm))

    if not columns:
        story.append(Paragraph("No records found for the selected report and filters.", styles["Normal"]))
    else:
        # Keep the PDF readable for wide datasets by using a landscape page
        # and proportionally sized columns. Long values wrap within cells.
        usable_width = page_size[0] - document.leftMargin - document.rightMargin
        col_width = usable_width / len(columns)
        widths = [col_width] * len(columns)
        data = [[Paragraph(escape(str(col)), header_style) for col in columns]]
        for record in records:
            row = []
            for column in columns:
                value = record.get(column)
                if isinstance(value, (dict, list, tuple, set)):
                    value = json.dumps(value, ensure_ascii=False, default=str)
                text_value = "" if value is None else str(value)
                row.append(Paragraph(escape(pdf_text(text_value)).replace("\\n", "<br/>"), cell_style))
            data.append(row)

        table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ]))
        story.append(table)

    document.build(story)
    return buffer.getvalue()


def build_report_export(
    db: Session,
    current_user: User,
    *,
    report_type: str,
    start_date: date | None = None,
    end_date: date | None = None,
    status: str | None = None,
    export_format: str = "csv",
    scope: str = "all",
    skip: int = 0,
    limit: int = 100,
    request: Request | None = None,
) -> tuple[bytes, str, str, int]:
    normalized_type = report_type.strip().lower()
    normalized_format = export_format.strip().lower()
    normalized_scope = scope.strip().lower()

    if normalized_format not in SUPPORTED_FORMATS:
        raise HTTPException(status_code=422, detail="Export format must be csv, xlsx or pdf.")
    if normalized_scope not in {"all", "page"}:
        raise HTTPException(status_code=422, detail="Export scope must be all or page.")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="Start date cannot be later than end date.")
    if skip < 0 or limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="Invalid page export range.")

    # Reuse the same report permission and row-level scoping as report reads.
    report_service.check_report_access(current_user, normalized_type)
    records = _collect_records(
        db, current_user, report_type=normalized_type,
        start_date=start_date, end_date=end_date, status=status,
        scope=normalized_scope, skip=skip, limit=limit,
    )

    filters = {
        "start_date": start_date.isoformat() if start_date else None,
        "end_date": end_date.isoformat() if end_date else None,
        "status": status,
        "scope": normalized_scope,
        "skip": skip if normalized_scope == "page" else None,
        "limit": limit if normalized_scope == "page" else None,
    }

    if normalized_format == "xlsx":
        content = _build_xlsx(normalized_type, records)
        extension = "xlsx"
        media_type = XLSX_MEDIA_TYPE
    elif normalized_format == "pdf":
        content = _build_pdf(normalized_type, records, filters)
        extension = "pdf"
        media_type = "application/pdf"
    else:
        content = _build_csv(records)
        extension = "csv"
        media_type = "text/csv; charset=utf-8"

    filters = {
        "start_date": start_date.isoformat() if start_date else None,
        "end_date": end_date.isoformat() if end_date else None,
        "status": status,
        "scope": normalized_scope,
        "skip": skip if normalized_scope == "page" else None,
        "limit": limit if normalized_scope == "page" else None,
    }
    audit_service.create_log(
        db,
        action="REPORT_EXPORT",
        module_name="reports",
        entity_type=normalized_type,
        actor_id=current_user.id,
        description=f"Exported {len(records)} {normalized_type} report records as {extension.upper()}.",
        new_values={
            "export_format": extension,
            "filters": filters,
            "record_count": len(records),
            "status": "SUCCESS",
        },
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent") if request else None,
        commit=True,
    )

    filename = f"{normalized_type}-{date.today().isoformat()}.{extension}"
    return content, filename, media_type, len(records)
