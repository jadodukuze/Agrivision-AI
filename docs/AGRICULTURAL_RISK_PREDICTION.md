# AI-Based Agricultural Risk Prediction System

## Project purpose

Add an agricultural risk prediction capability to AgriVision AI without replacing or weakening the existing farmer case-management and agricultural expert-review workflows.

The system is intended to estimate agricultural risks from observed and historical farm, soil, crop, and weather data. Predictions are decision-support estimates, not guarantees or substitutes for qualified agricultural advice.

## Initial implementation principles

- Build the risk-prediction capability as a separate module within the existing FastAPI application.
- Preserve all existing authentication, farmer, expert, administrator, and crop-case routes.
- Keep risk prediction data separate from crop-health case records.
- Store input observations, model version, prediction probability, risk category, and prediction timestamp for traceability.
- Never present invented or unvalidated values as real predictions.
- Do not enable production predictions until a suitable dataset, held-out evaluation, and agricultural expert review are complete.
- Do not automatically prescribe pesticide products or application rates.

## Proposed first release

The first release should establish the data and prediction pipeline for crop-farming risks. The model interface should support multiple risk types, with the initial practical candidates being:

1. Drought / water-stress risk.
2. Excessive-rainfall risk.
3. Low crop-production risk.

The exact crops, geographic coverage, forecast horizon, and risk labels must be agreed with agricultural stakeholders and supported by the available dataset before model training.

## Main user capabilities

### Farmer
- Register farm details and identify crop and location.
- Submit or review farm observations.
- Request a risk assessment when sufficient input data is available.
- View risk category, probability, model date/version, and explanation of the main contributing factors.
- View historical risk assessments and practical, non-prescriptive guidance.

### Agricultural expert
- Review submitted farm information and risk assessments.
- Record validation notes and expert feedback.
- Flag unsuitable or incomplete input data.

### Administrator
- Manage supported crops, locations, and reference data.
- View system-level prediction and usage summaries.
- Track model versions and evaluation status.

## Proposed data inputs

- Farm location and cultivated area.
- Crop type and planting date / growth stage.
- Rainfall observations and forecasts.
- Temperature and humidity observations.
- Soil measurements where available (for example, moisture and pH).
- Historical harvest quantity and cultivated area.
- Verified historical risk events and expert labels.

Each prediction must record which inputs were actually available. Missing measurements must not be silently treated as observed values.

## Prediction pipeline

1. Validate and normalize submitted observations.
2. Check required fields, date ranges, units, and missing values.
3. Prepare model features using a versioned preprocessing pipeline.
4. Run the selected, trained model.
5. Return a probability or score only when the model supports calibrated output.
6. Map the output to a documented risk category using thresholds selected during validation.
7. Store the result with model version and input provenance.
8. Display limitations and route high-impact or uncertain cases for expert review.

## Model development and evaluation

Candidate models may include a baseline logistic-regression or decision-tree classifier and, where justified by dataset size and quality, random forest or gradient-boosting models.

Evaluation must use a held-out test set and avoid data leakage. For time-dependent data, use chronological validation. Report suitable metrics such as precision, recall, F1-score, ROC-AUC where applicable, and a confusion matrix. For probability outputs, assess calibration. Compare against a simple baseline.

A model must not be described as accurate until measured results are available. Training data provenance, license, collection period, geographic coverage, class balance, and known limitations must be documented.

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

- `farms`: owner, farm name, location, cultivated area, and timestamps.
- `farm_crops`: farm, crop type, planting date, and growth stage.
- `farm_observations`: observation type, value, unit, source, and observed-at time.
- `risk_assessments`: farm/crop, risk type, probability or score, category, model version, input summary, and created-at time.
- `risk_assessment_reviews`: assessment, reviewer, review status, notes, and reviewed-at time.
- `model_versions`: model identifier, version, training dataset reference, evaluation summary, and activation status.

## Delivery phases

1. Repository review and non-breaking architecture.
2. Data model, migrations, and validation.
3. Risk assessment service with deterministic baseline behavior for tests.
4. Dataset sourcing, preprocessing, and reproducible model training.
5. Model evaluation and expert validation.
6. Authenticated API integration.
7. Farmer, expert, and administrator interface updates.
8. Automated tests, security review, and deployment checks.
9. Documentation of limitations and operational monitoring.

## Safety, privacy, and responsible use

- Do not commit real farmer personal data, private farm records, credentials, or API keys.
- Use synthetic fixtures only for automated tests, and label them clearly.
- Obtain permission and document the license for external datasets.
- Treat weather forecasts as uncertain and record their source and issue time.
- Display the forecast horizon, data freshness, model version, and limitations.
- Do not present a risk score as a certainty or as a professional diagnosis.
- Keep agricultural experts involved in validation and recommendations.

## Open research decisions

Before activating a trained model, confirm:
- The initial geographic coverage and target crops.
- Which risk types are in scope for the first evaluated model.
- The prediction horizon (for example, near-term weather risk or seasonal production risk).
- The available, licensed historical dataset and its label quality.
- Which agricultural experts will review the model outputs.
