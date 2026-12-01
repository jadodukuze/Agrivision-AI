# Rwanda Agricultural Data Import Framework

## Purpose

This framework provides an administrator-controlled first stage for bringing public agricultural datasets into AgriVision AI. It is a **staging/import facility**, not a census of every farm, a fully harmonized data warehouse, or an AI training pipeline.

## Initial supported formats and limits

- UTF-8 CSV and JSON files.
- Maximum file size: 5 MB.
- Maximum records per batch: 5,000.
- Maximum columns: 100.
- Maximum cell length: 20,000 characters.
- Direct personal-information columns such as email, phone, respondent/farmer name, and personal address are rejected.
- Files are not fetched automatically from source URLs. An administrator uploads the dataset and records its source metadata.

## Administrator workflow

1. Confirm that the dataset's individual page permits the intended reuse.
2. Download the dataset from its official publisher.
3. Remove direct personal identifiers and confidential fields.
4. Call `POST /api/v1/admin/data-imports/preview` with the file and metadata.
5. Inspect the preview, column names, row count, and SHA-256 checksum.
6. Call `POST /api/v1/admin/data-imports` to save the batch in staging.
7. Retrieve staged batches using `GET /api/v1/admin/data-imports` and `GET /api/v1/admin/data-imports/{id}`.

All endpoints require an administrator access token. Preview does not write to the database. Staged records preserve normalized source column names and values; the importer does not guess units, merge seasons, infer missing values, or assign risk labels.

## Provenance required for every batch

- Dataset title.
- Publishing institution.
- Official HTTPS source URL.
- License or reuse conditions.
- Reference period / agricultural season.
- Original filename, file format, SHA-256 checksum, import timestamp, and administrator ID.

## Initial Rwanda sources to evaluate

- Rwanda Data Sharing Platform: https://data.gov.rw/
- NISR Seasonal Agricultural Survey: https://gis.statistics.gov.rw/data-sources/surveys/Seasonal-Agricultural-Survey
- NISR microdata catalog: https://www.microdatabk.statistics.gov.rw/home
- Rwanda geospatial services: https://geodata.rw/

The Data Sharing Platform describes national Seasonal Agricultural Survey datasets covering sampled plots and farms across Rwanda. These are survey samples, not a census of every farm. Some microdata may require registration or approval; review each dataset's access conditions and reuse terms before import.

## What this framework does not do yet

- It does not automatically download from data portals or scrape their APIs.
- It does not harmonize different seasons' column definitions or measurement units.
- It does not validate every row against official sector/cell/village codes.
- It does not create AI risk labels or train a model.
- It does not make nationwide prediction claims.

The next stage is a documented harmonization layer with source-specific mapping profiles, unit normalization, geographic validation, missing-value handling, quality reports, and expert sign-off. Model training must remain disabled until representative licensed data and reliable labels are available.


## Harmonization preview (Phase 2)

An administrator can preview standardized values for a staged batch using
`POST /api/v1/admin/data-imports/{batch_id}/harmonize-preview`.

Required explicit source columns: `district_column` and `crop_column`.
Optional mappings: `season_column`, `area_column`, `rainfall_column`,
and `temperature_column`. If a measurement column is selected, its source
unit must also be selected:

- Area: `ha` or `acre` (output hectares).
- Rainfall: `mm` or `cm` (output millimetres).
- Temperature: `c` or `f` (output Celsius).

The first version recognizes the 30 districts already listed in the repository's
Rwanda administrative reference and a conservative list of crop aliases. It
derives province from the district reference. It does not validate sector/cell/
village names because a verified, current hierarchy has not yet been added.
Unknown districts/crops and invalid numeric values are flagged for review, not
guessed. Season labels are preserved as supplied and are never inferred.

This endpoint is preview-only: it does not change the staged batch, publish
harmonized data, or enable AI training. Before using administrative boundary
data for production, confirm the current authoritative version and permissions
with the responsible national data steward. The Rwanda geodata portal warns
that its boundary dataset is maintained over time and that RLA should confirm
the latest version and transfer permissions.


## Phase 3: weather anomaly screening foundation

The codebase includes a conservative statistical screening helper in
`backend/app/risk_screening.py`. It compares a current rainfall/temperature
observation with at least five supplied historical observations and flags
values at least two sample standard deviations from that baseline.

This is **not an AI model and does not produce a crop-risk level or probability**.
It reports statistical anomalies only. Historical observations must be
comparable by location, season, and measurement period; users must not compare
unrelated farms or seasons. The helper explicitly leaves `risk_level` as
`insufficient_data` and sets `prediction_enabled` to false. The next model
stage requires licensed representative historical data, verified crop/season
labels, agronomist-approved features, train/validation/test separation, and
documented evaluation across districts and seasons.
