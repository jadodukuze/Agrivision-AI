# Rwanda Agricultural Data Readiness

## Purpose

This document records public data sources that may support future research and model development for AgriVision AI. Listing a source does not mean its data has already been downloaded, cleaned, licensed for every use, or approved for model training.

## Administrative reference data

- Source: Government of Rwanda, Local Government directory.
- URL: https://www.gov.rw/government/directory/local-government
- Use in this repository: province-to-district reference list in `backend/app/data/rwanda_admin_divisions.json`.
- Coverage: City of Kigali and four provinces, containing 30 districts.
- Limitation: this repository does not yet contain verified sector, cell, or village lists. Those fields remain optional free-text values and must not be represented as validated administrative codes.

## Candidate agricultural datasets

### 1. Rwanda Seasonal Agricultural Survey (SAS)

- Portal: https://data.gov.rw/collections/aebd0f22-97cb-4dbd-a6c8-9464213a125c
- Publisher: National Institute of Statistics of Rwanda (NISR).
- Collection: Rwanda Seasonal Agricultural Survey.
- Candidate variables described by the portal include crop production and yield, land use, improved seed use, fertilizer use, pesticide use, irrigation, and soil conservation practices.
- Potential research use: descriptive analysis of crop production, seasonal patterns, and agricultural practices.
- Important limitation: the survey is based on sampled agricultural plots and households. It is not a complete census of every farm and is not automatically a labelled dataset for drought, flood, pest, disease, or livestock-health prediction.

### 2. Season C: Crop Production (2021/2022 agricultural year)

- Dataset page: https://data.gov.rw/datasets/210d9061-89eb-4f5a-98c9-331af281041e
- Publisher: NISR.
- Format listed: CSV and JSON.
- Geographic coverage described by the portal: national coverage across Rwanda, including provinces and districts.
- Candidate variables: crop identification, seed use, harvest quantities, production comparison, crop use, pre-harvest and post-harvest losses, harvested area, and yield indicators.
- The dataset page states that the data may be reused, shared, and adapted, including commercially, provided the source is credited and NISR is not represented as endorsing resulting work. Re-check the dataset page and its current terms before any new use.

### 3. Season A: Screening Crops (2021/2022 agricultural year)

- Dataset page: https://data.gov.rw/datasets/26e9cbc1-d43b-4d93-93ae-15eeda17fe98
- Publisher: NISR.
- Format listed: CSV and JSON.
- Candidate variables: plot identification, plot size, land use, cropping system, crop names/categories, crop coverage, planting status, harvest status, and expected harvest period.
- Potential research use: crop distribution, seasonal planting/harvest analysis, and crop reference vocabulary.
- Limitation: sampled observations do not represent every farm, and the dataset does not by itself provide verified disease or weather-risk labels.

### 4. Season B: Agricultural Practices Summary (2023/2024)

- Portal: https://data.gov.rw/datasets
- Publisher: NISR.
- Candidate variables described by the portal include soil erosion status, anti-erosion measures, land consolidation, equipment, labour, irrigation techniques, water sources, and irrigation costs.
- Potential research use: understanding agricultural practices and possible explanatory variables for later expert-led studies.
- Before use: locate the exact dataset record and review its current download and reuse conditions.

## Safe ingestion process

1. Download only datasets whose individual portal pages permit the intended use.
2. Record the exact dataset title, publisher, URL, retrieval date, version/season, license or reuse terms, and file checksum.
3. Keep the untouched source file separate from cleaned data.
4. Never commit private farmer information, passwords, access tokens, or other secrets.
5. Remove direct identifiers and assess re-identification risks before creating research extracts.
6. Preserve survey weights, season, district, crop, plot identifiers, and missing-value meanings where supplied.
7. Document units and definitions before combining columns from different seasons.
8. Split training and evaluation data by time and, where possible, by district to test generalization.
9. Do not treat survey estimates or reported associations as proof of causal risk.
10. Require agricultural expert review and documented evaluation before activating any prediction.

## Model readiness rules

The application must not display an AI probability, risk score, or accuracy claim until all of the following exist:

- A documented target label with a clear definition and observation period.
- Data with adequate coverage for the intended crop/activity, season, and geographic scope.
- A documented source and reuse permission.
- A reproducible preprocessing pipeline and data-quality report.
- Held-out evaluation, including district/season generalization checks.
- Appropriate metrics, calibration checks, limitations, and expert sign-off.
- A model version record that can be traced to the dataset and code used.

Until then, farm requests remain expert-review requests and the API returns no model probability.

## Current implementation status

- [x] Rwanda province and district reference data added.
- [x] Public API endpoint exposes the reference list.
- [x] Farm registration validates that a district belongs to the selected province.
- [x] Farmer form uses dependent province/district selectors.
- [ ] Verified sector, cell, and village reference data.
- [ ] Approved data acquisition and reproducible import pipeline.
- [ ] Data-quality and exploratory analysis reports.
- [ ] Expert-approved prediction targets and validated model.
