"""Conservative harmonization helpers for Rwanda agricultural datasets.

Only explicitly mapped fields and known aliases are standardized. Original
source records are retained in the report; no missing values are imputed.
"""
import json
import re
import unicodedata
from pathlib import Path

GEOGRAPHY = json.loads(
    (Path(__file__).resolve().parent / "data" / "rwanda_admin_divisions.json").read_text(encoding="utf-8")
)
DISTRICT_TO_PROVINCE = {
    district.casefold(): province["name"]
    for province in GEOGRAPHY["provinces"]
    for district in province["districts"]
}
CANONICAL_DISTRICTS = {
    district.casefold(): district
    for province in GEOGRAPHY["provinces"]
    for district in province["districts"]
}
CROP_ALIASES = {
    "maize": "maize",
    "corn": "maize",
    "zea mays": "maize",
    "common bean": "beans",
    "common beans": "beans",
    "bean": "beans",
    "beans": "beans",
    "irish potato": "irish_potato",
    "irish potatoes": "irish_potato",
    "potato": "irish_potato",
    "sweet potato": "sweet_potato",
    "sweet potatoes": "sweet_potato",
    "cassava": "cassava",
    "manioc": "cassava",
    "rice": "rice",
    "sorghum": "sorghum",
    "wheat": "wheat",
    "banana": "banana",
    "bananas": "banana",
    "coffee": "coffee",
    "tea": "tea",
    "soybean": "soybean",
    "soybeans": "soybean",
    "soya": "soybean",
}


def _key(value):
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def harmonize_records(records, mapping):
    """Return a preview report; does not write to storage or alter input rows.

    mapping keys: district, crop, season, area, area_unit, rainfall,
    rainfall_unit, temperature, temperature_unit. Column values are source
    header names; units must be explicitly selected by the administrator.
    """
    allowed_units = {
        "area": {"ha", "acre"},
        "rainfall": {"mm", "cm"},
        "temperature": {"c", "f"},
    }
    for dimension in ("area", "rainfall", "temperature"):
        unit = mapping.get(f"{dimension}_unit")
        if unit and unit not in allowed_units[dimension]:
            raise ValueError(f"Unsupported {dimension} unit: {unit}")

    output = []
    issues = []
    for row_number, source in enumerate(records, start=1):
        result = {"source_row": row_number}
        row_issues = []
        district_field = mapping.get("district")
        raw_district = source.get(district_field) if district_field else None
        district_key = _key(raw_district)
        district = CANONICAL_DISTRICTS.get(district_key)
        result["district"] = district
        result["province"] = DISTRICT_TO_PROVINCE.get(district_key)
        if not district:
            row_issues.append("district_missing" if not district_key else "district_unrecognized")

        crop_field = mapping.get("crop")
        raw_crop = source.get(crop_field) if crop_field else None
        crop_key = _key(raw_crop)
        crop = CROP_ALIASES.get(crop_key)
        result["crop"] = crop
        if not crop:
            row_issues.append("crop_missing" if not crop_key else "crop_unrecognized")

        season_field = mapping.get("season")
        raw_season = source.get(season_field) if season_field else None
        result["season"] = str(raw_season).strip() if raw_season is not None and str(raw_season).strip() else None
        if season_field and result["season"] is None:
            row_issues.append("season_missing")

        for dimension in ("area", "rainfall", "temperature"):
            field = mapping.get(dimension)
            raw_value = source.get(field) if field else None
            value = _number(raw_value)
            unit = mapping.get(f"{dimension}_unit")
            canonical_unit = {"area": "ha", "rainfall": "mm", "temperature": "c"}.get(dimension)
            if value is not None and unit:
                if dimension == "area" and unit == "acre":
                    value *= 0.4046856422
                elif dimension == "rainfall" and unit == "cm":
                    value *= 10
                elif dimension == "temperature" and unit == "f":
                    value = (value - 32) * 5 / 9
            result[f"{dimension}_value"] = value
            result[f"{dimension}_unit"] = canonical_unit if value is not None and unit else (unit if value is not None else None)
            if field and raw_value not in (None, "") and value is None:
                row_issues.append(f"{dimension}_not_numeric")

        result["quality_status"] = "needs_review" if row_issues else "mapped"
        result["issues"] = row_issues
        output.append(result)
        issues.extend({"row": row_number, "code": issue} for issue in row_issues)

    return {
        "status": "preview_only",
        "records_received": len(records),
        "records_mapped": sum(row["quality_status"] == "mapped" for row in output),
        "records_needing_review": sum(row["quality_status"] == "needs_review" for row in output),
        "issue_count": len(issues),
        "canonical_units": {"area": "ha", "rainfall": "mm", "temperature": "c"},
        "geography_reference": GEOGRAPHY.get("source"),
        "geography_reference_note": GEOGRAPHY.get("note"),
        "records": output,
        "issues": issues,
        "message": "Preview only. No staged data was changed and no values were imputed.",
    }
