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
