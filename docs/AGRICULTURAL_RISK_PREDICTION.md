# AI-Based Agricultural Risk Prediction System

## Project purpose

Add a nationwide agricultural risk prediction capability to AgriVision AI without replacing or weakening the existing farmer case-management and agricultural expert-review workflows.

The intended coverage is **farms across all districts of Rwanda**, not one district or one crop. The platform should be designed to support different crop types and, in later validated modules, livestock and other agricultural activities. Predictions are decision-support estimates, not guarantees or substitutes for qualified agricultural advice.

## Nationwide scope and phased delivery

The system should be geographically configurable for all provinces and districts of Rwanda. A farmer should be able to register a farm in any supported district and select the relevant agricultural activity and crop or livestock type.

Nationwide coverage is a product scope, not a claim that suitable training data already exists for every location, crop, season, or risk. Before a risk model is enabled for a particular combination, the project must verify that representative, licensed data and reliable labels exist. Where evidence is insufficient, the system must clearly report that a prediction is unavailable rather than inventing a score.

The first implementation should build a reusable nationwide data platform and risk-assessment framework. Model deployment should be phased by risk type and agricultural activity according to data readiness and expert validation. The initial evaluated model can focus on weather-related crop-production risks across supported crops and districts, then expand to pest/disease and livestock risks when suitable datasets are available.

## Initial implementation principles

- Build the risk-prediction capability as a separate module within the existing FastAPI application.
- Preserve all existing authentication, farmer, expert, administrator, and crop-case routes.
- Keep risk prediction data separate from crop-health case records.
- Store input observations, model version, prediction probability, risk category, geographic coverage, and prediction timestamp for traceability.
- Never present invented or unvalidated values as real predictions.
- Do not enable production predictions until a suitable dataset, held-out evaluation, and agricultural expert review are complete.
- Do not automatically prescribe pesticide products or application rates.

## Risk categories to support over time

The framework should allow independently validated models for:

1. Drought / water-stress risk.
2. Excessive-rainfall and flooding risk.
3. Low crop-production / yield risk.
4. Crop pest and disease risk.
5. Soil and land-condition risk.
6. Livestock health and production risk, when appropriate data and expert labels are available.

The exact risk types, target crops or livestock, prediction horizon, and risk labels must be agreed with agricultural stakeholders and supported by the available data before model training.

## Main user capabilities

### Farmer
- Register one or more farms in any supported district in Rwanda.
- Record farm location, agricultural activity, crop or livestock type, and relevant production details.
- Submit or review farm observations.
- Request a risk assessment when sufficient input data is available for the selected location and activity.
- View risk category, probability, model date/version, geographic applicability, and explanation of the main contributing factors.
- View historical risk assessments and practical, non-prescriptive guidance.

### Agricultural expert
- Review submitted farm information and risk assessments.
- Record validation notes and expert feedback.
- Flag unsuitable or incomplete input data.
- Help validate risk categories and recommendations for different agricultural zones and activities.

### Administrator
- Manage Rwanda's province, district, and sector reference data.
- Manage supported crops, livestock types, and agricultural activities.
- View system-level prediction and usage summaries.
- Track model versions, geographic coverage, and evaluation status.

## Proposed data inputs

- Farm location (province, district, sector, and coordinates where available) and cultivated area.
- Agricultural activity and crop or livestock type.
- Crop planting date / growth stage or relevant livestock production details.
- Rainfall observations and forecasts.
- Temperature and humidity observations.
- Soil measurements where available (for example, moisture and pH).
- Historical harvest quantity and cultivated area.
- Verified historical pest, disease, livestock health, and other risk events with expert labels where applicable.

Each prediction must record which inputs were actually available. Missing measurements must not be silently treated as observed values.

## Prediction pipeline

1. Validate and normalize submitted observations.
2. Check required fields, date ranges, units, geographic coverage, and missing values.
3. Confirm that the selected model is validated for the farm's location, activity, and crop/livestock type.
4. Prepare model features using a versioned preprocessing pipeline.
5. Run the selected, trained model.
6. Return a probability or score only when the model supports calibrated output.
7. Map the output to a documented risk category using thresholds selected during validation.
8. Store the result with model version and input provenance.
9. Display limitations and route high-impact or uncertain cases for expert review.

## Model development and evaluation

Candidate models may include a baseline logistic-regression or decision-tree classifier and, where justified by dataset size and quality, random forest or gradient-boosting models.

Evaluation must use held-out data and avoid data leakage. For time-dependent data, use chronological validation. Evaluation should also test generalization across districts and seasons; a model trained in one location must not automatically be assumed reliable nationwide. Report suitable metrics such as precision, recall, F1-score, ROC-AUC where applicable, and a confusion matrix. For probability outputs, assess calibration. Compare against a simple baseline.

A model must not be described as accurate until measured results are available. Training data provenance, license, collection period, geographic coverage, crop/activity coverage, class balance, and known limitations must be documented.

## Proposed technical design

- Backend: existing Python / FastAPI application.
- Data processing: Pandas and NumPy.
- Machine learning: Scikit-learn.
- Persistence: existing SQLAlchemy database layer and Alembic migrations.
- Frontend: existing HTML, CSS, and JavaScript application.
- Testing: pytest, including input validation, authorization, prediction service, and API tests.

Dependencies should be added only when required and pinned or bounded consistently with the existing project.

## Proposed API surface

The final route names and schemas should be aligned with the existing API conventions. Candidate endpoints:

- `POST /api/v1/farms` — register a farm.
- `GET /api/v1/farms/mine` — list the signed-in farmer's farms.
- `POST /api/v1/farms/{farm_id}/observations` — submit validated observations.
- `POST /api/v1/farms/{farm_id}/risk-assessments` — request a risk assessment.
- `GET /api/v1/risk-assessments/mine` — view the farmer's assessment history.
- Expert review endpoints for validating assessments and recording notes.

All farmer-owned resources must be protected by ownership checks. Expert and administrator access must follow the existing role-based authorization model.

## Proposed database entities

- `farms`: owner, farm name, province, district, sector, optional coordinates, agricultural activity, and timestamps.
- `farm_crops`: farm, crop type, planting date, and growth stage.
- `farm_livestock`: farm, livestock type, herd/flock size, and relevant production details.
- `farm_observations`: observation type, value, unit, source, and observed-at time.
- `risk_assessments`: farm/crop/activity, risk type, probability or score, category, model version, geographic applicability, input summary, and created-at time.
- `risk_assessment_reviews`: assessment, reviewer, review status, notes, and reviewed-at time.
- `model_versions`: model identifier, version, training dataset reference, evaluation summary, supported geography/activity, and activation status.

## Delivery phases

1. Repository review and non-breaking architecture.
2. Nationwide farm location and agricultural activity reference data.
3. Data model, migrations, and validation.
4. Risk assessment service with deterministic baseline behavior for tests.
5. Dataset sourcing, preprocessing, and reproducible model training.
6. Model evaluation, district/season generalization checks, and expert validation.
7. Authenticated API integration.
8. Farmer, expert, and administrator interface updates.
9. Automated tests, security review, and deployment checks.
10. Phased activation by risk type and geographic/data readiness.
11. Documentation of limitations and operational monitoring.

## Safety, privacy, and responsible use

- Do not commit real farmer personal data, private farm records, credentials, or API keys.
- Use synthetic fixtures only for automated tests, and label them clearly.
- Obtain permission and document the license for external datasets.
- Treat weather forecasts as uncertain and record their source and issue time.
- Display the forecast horizon, data freshness, model version, geographic applicability, and limitations.
- Do not present a risk score as a certainty or as a professional diagnosis.
- Keep agricultural experts involved in validation and recommendations.

## Open research decisions

Before activating a trained model, confirm:
- The representative datasets available for Rwanda's districts and agricultural zones.
- Which crops, livestock activities, and risk types have enough reliable data for the first model.
- The prediction horizon (for example, near-term weather risk or seasonal production risk).
- The available, licensed historical dataset and its label quality.
- Which agricultural experts will review the model outputs.
