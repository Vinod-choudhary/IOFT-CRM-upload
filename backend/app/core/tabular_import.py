"""Safe CSV/XLSX reader shared by CRM bulk-import modules."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Any

from fastapi import HTTPException


def read_tabular_rows(raw: bytes, filename: str, *, max_bytes: int, max_rows: int) -> tuple[list[str], list[tuple[int, dict[str, Any]]]]:
    """Return normalized headers and (source row number, row mapping) pairs.

    Supports UTF-8 CSV and the first worksheet of XLSX workbooks. XLSX is
    loaded read-only/data-only and macro-enabled or legacy XLS files are rejected.
    """
    if not raw:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Files must not exceed {max_bytes // (1024 * 1024)} MB.")

    suffix = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
    if suffix == "csv":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="CSV must use UTF-8 encoding.") from exc
        reader = csv.reader(io.StringIO(text))
        matrix = list(reader)
    elif suffix == "xlsx":
        try:
            from openpyxl import load_workbook
            workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            worksheet = workbook.active
            matrix = list(worksheet.iter_rows(values_only=True))
            workbook.close()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="The XLSX workbook is invalid or cannot be read.") from exc
    else:
        raise HTTPException(status_code=400, detail="Upload a .csv or .xlsx file. Legacy .xls and macro-enabled workbooks are not supported.")

    if not matrix:
        raise HTTPException(status_code=400, detail="The uploaded file has no header row.")
    headers = [str(value or "").strip().lower() for value in matrix[0]]
    if not any(headers):
        raise HTTPException(status_code=400, detail="The uploaded file has no header row.")
    if len(headers) != len(set(headers)):
        raise HTTPException(status_code=400, detail="The uploaded file contains duplicate column names.")

    rows: list[tuple[int, dict[str, Any]]] = []
    for row_number, values in enumerate(matrix[1:], start=2):
        if row_number > max_rows + 1:
            raise HTTPException(status_code=413, detail=f"The file may contain at most {max_rows} data rows.")
        values = list(values)
        if len(values) > len(headers) and any(v not in (None, "") for v in values[len(headers):]):
            raise HTTPException(status_code=400, detail=f"Row {row_number} contains values beyond the header columns.")
        record: dict[str, Any] = {}
        for index, key in enumerate(headers):
            if not key:
                continue
            value = values[index] if index < len(values) else None
            if isinstance(value, (datetime, date)):
                value = value.isoformat()
            elif value is None:
                value = ""
            elif not isinstance(value, str):
                value = str(value)
            record[key] = value.strip() if isinstance(value, str) else value
        if any(value not in (None, "") for value in record.values()):
            rows.append((row_number, record))
    if not rows:
        raise HTTPException(status_code=400, detail="The uploaded file contains no data rows.")
    return headers, rows
