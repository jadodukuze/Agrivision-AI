"""Safe CSV/JSON staging parser for public agricultural datasets.

This module deliberately preserves source columns instead of guessing that
different survey seasons use identical definitions.
"""
import csv
import hashlib
import io
import json
import re
from typing import Any

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 100
MAX_CELL_CHARS = 20000
SUPPORTED_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/json",
    "text/json",
}
SUPPORTED_EXTENSIONS = {".csv", ".json"}
SENSITIVE_HEADER_PARTS = {
    "email", "phone", "telephone", "national_id", "nationalid",
    "respondent_name", "farmer_name", "full_name", "personal_address",
}


class DatasetImportError(ValueError):
    pass


def normalize_header(value: Any) -> str:
    text = str(value or "").strip().lstrip("\ufeff").lower()
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    if not text:
        raise DatasetImportError("Every dataset column must have a non-empty name.")
    return text


def _safe_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        if isinstance(value, str) and len(value) > MAX_CELL_CHARS:
            raise DatasetImportError("A dataset cell exceeds the 20,000-character limit.")
        return value
    if isinstance(value, (list, dict)):
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        if len(encoded) > MAX_CELL_CHARS:
            raise DatasetImportError("A dataset cell exceeds the 20,000-character limit.")
        return encoded
    return str(value)


def parse_dataset(filename: str, content: bytes) -> dict[str, Any]:
    if not content:
        raise DatasetImportError("The uploaded dataset is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise DatasetImportError("Dataset files must not exceed 5 MB.")
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in SUPPORTED_EXTENSIONS:
        raise DatasetImportError("Upload a CSV or JSON dataset.")
    digest = hashlib.sha256(content).hexdigest()

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetImportError("The dataset must use UTF-8 text encoding.") from exc

    if extension == ".csv":
        try:
            reader = csv.DictReader(io.StringIO(text, newline=""))
            if not reader.fieldnames:
                raise DatasetImportError("The CSV file must contain a header row.")
            headers = [normalize_header(item) for item in reader.fieldnames]
            if len(headers) > MAX_COLUMNS:
                raise DatasetImportError("A dataset may contain at most 100 columns.")
            if len(set(headers)) != len(headers):
                raise DatasetImportError("Column names must be unique after normalization.")
            raw_rows = []
            for row in reader:
                if len(raw_rows) >= MAX_ROWS:
                    raise DatasetImportError("A single import may contain at most 5,000 rows.")
                if not row or all(value is None or not str(value).strip() for key, value in row.items() if key is not None):
                    continue
                if row.get(None):
                    raise DatasetImportError("A CSV row contains more values than the header defines.")
                raw_rows.append({headers[index]: _safe_value(row.get(original)) for index, original in enumerate(reader.fieldnames)})
        except csv.Error as exc:
            raise DatasetImportError("The CSV file could not be parsed.") from exc
    else:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise DatasetImportError("The JSON file is not valid JSON.") from exc
        if isinstance(payload, dict):
            payload = payload.get("records", payload.get("data"))
        if not isinstance(payload, list) or not payload:
            raise DatasetImportError("JSON must contain a non-empty array of record objects (or a 'records'/'data' array).")
        if len(payload) > MAX_ROWS:
            raise DatasetImportError("A single import may contain at most 5,000 rows.")
        if not all(isinstance(row, dict) for row in payload):
            raise DatasetImportError("Every JSON dataset record must be an object.")
        raw_rows = []
        headers_set = set()
        for row in payload:
            normalized = {}
            for key, value in row.items():
                header = normalize_header(key)
                normalized[header] = _safe_value(value)
                headers_set.add(header)
            raw_rows.append(normalized)
        headers = sorted(headers_set)
        if len(headers) > MAX_COLUMNS:
            raise DatasetImportError("A dataset may contain at most 100 columns.")

    if not raw_rows:
        raise DatasetImportError("The dataset contains no non-empty records.")
    sensitive = sorted(
        header for header in headers
        if any(part in header for part in SENSITIVE_HEADER_PARTS)
    )
    if sensitive:
        raise DatasetImportError(
            "The dataset appears to contain direct personal-information columns "
            f"({', '.join(sensitive)}). Remove these columns before importing."
        )
    return {
        "sha256": digest,
        "format": extension[1:],
        "headers": headers,
        "row_count": len(raw_rows),
        "records": raw_rows,
    }
