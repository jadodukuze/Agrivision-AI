import uuid

import pytest
from fastapi.testclient import TestClient

from app.database import Base
from app.main import app
from app.models import User
from app.security import create_access_token, hash_password
from test_api import test_engine, TestingSessionLocal, register_and_login, auth


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    with TestClient(app) as test_client:
        yield test_client


def _import_admin_token():
    db = TestingSessionLocal()
    try:
        admin = User(
            full_name="Import Test Admin",
            email=f"import-admin-{uuid.uuid4().hex[:10]}@example.com",
            password_hash=hash_password("StrongImportPass123"),
            role="admin",
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return create_access_token(admin.id, admin.role)
    finally:
        db.close()


def _import_form_data():
    return {
        "source_title": "Rwanda Seasonal Agricultural Survey - test extract",
        "publisher": "National Institute of Statistics of Rwanda",
        "source_url": "https://data.gov.rw/datasets/example",
        "license_terms": "Public dataset; attribution required; verify current terms.",
        "reference_period": "Season B 2023/2024",
    }


def test_data_import_requires_admin(client):
    token = register_and_login(client)
    response = client.post(
        "/api/v1/admin/data-imports/preview",
        headers=auth(token),
        data=_import_form_data(),
        files={"file": ("sample.csv", b"district,crop\nMusanze,Maize\n", "text/csv")},
    )
    assert response.status_code == 403


def test_admin_can_preview_csv_without_saving(client):
    token = _import_admin_token()
    response = client.post(
        "/api/v1/admin/data-imports/preview",
        headers=auth(token),
        data=_import_form_data(),
        files={"file": ("sample.csv", b"District,Crop\nMusanze,Maize\nHuye,Beans\n", "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["row_count"] == 2
    assert body["headers"] == ["district", "crop"]
    assert body["status"] == "preview_only"
    assert body["sample_records"][0]["district"] == "Musanze"
    assert client.get("/api/v1/admin/data-imports", headers=auth(token)).json() == []


def test_admin_can_stage_json_dataset_with_provenance(client):
    token = _import_admin_token()
    content = b'{"records":[{"district":"Musanze","crop":"Irish potato"},{"district":"Huye","crop":"Beans"}]}'
    response = client.post(
        "/api/v1/admin/data-imports",
        headers=auth(token),
        data=_import_form_data(),
        files={"file": ("sample.json", content, "application/json")},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["row_count"] == 2
    assert body["status"] == "staged"
    details = client.get(f"/api/v1/admin/data-imports/{body['id']}", headers=auth(token))
    assert details.status_code == 200
    assert details.json()["license_terms"] == _import_form_data()["license_terms"]
    assert details.json()["records"][0]["district"] == "Musanze"


def test_import_rejects_direct_personal_information_columns(client):
    token = _import_admin_token()
    response = client.post(
        "/api/v1/admin/data-imports/preview",
        headers=auth(token),
        data=_import_form_data(),
        files={"file": ("sample.csv", b"district,farmer_name\nMusanze,Example Person\n", "text/csv")},
    )
    assert response.status_code == 422
    assert "personal-information" in response.json()["detail"]


def test_import_rejects_duplicate_normalized_csv_headers(client):
    token = _import_admin_token()
    response = client.post(
        "/api/v1/admin/data-imports/preview",
        headers=auth(token),
        data=_import_form_data(),
        files={"file": ("sample.csv", b"District,district\nMusanze,Musanze\n", "text/csv")},
    )
    assert response.status_code == 422


def test_harmonizer_maps_rwanda_district_crop_and_explicit_units():
    from app.data_harmonization import harmonize_records

    report = harmonize_records(
        [{"district": "musanze", "crop_name": "Corn", "season_name": "Season A", "area": "2", "rain": "12", "temp": "68"}],
        {
            "district": "district",
            "crop": "crop_name",
            "season": "season_name",
            "area": "area",
            "area_unit": "acre",
            "rainfall": "rain",
            "rainfall_unit": "cm",
            "temperature": "temp",
            "temperature_unit": "f",
        },
    )
    row = report["records"][0]
    assert row["district"] == "Musanze"
    assert row["province"] == "Northern Province"
    assert row["crop"] == "maize"
    assert row["area_value"] == pytest.approx(0.8093712844)
    assert row["rainfall_value"] == 120
    assert row["temperature_value"] == pytest.approx(20)
    assert row["quality_status"] == "mapped"


def test_harmonizer_does_not_guess_unknown_district_or_crop():
    from app.data_harmonization import harmonize_records

    report = harmonize_records(
        [{"district_name": "Unknown Place", "crop_name": "Unknown Crop"}],
        {"district": "district_name", "crop": "crop_name"},
    )
    row = report["records"][0]
    assert row["district"] is None
    assert row["crop"] is None
    assert row["quality_status"] == "needs_review"
    assert "district_unrecognized" in row["issues"]
    assert "crop_unrecognized" in row["issues"]


def test_harmonizer_rejects_unknown_units():
    from app.data_harmonization import harmonize_records

    with pytest.raises(ValueError):
        harmonize_records([], {"area_unit": "hectares"})


def test_weather_screening_flags_anomaly_without_claiming_crop_risk():
    from app.risk_screening import screen_weather_anomalies

    history = [
        {"rainfall_mm": value, "temperature_c": 22 + (value / 100)}
        for value in (90, 95, 100, 105, 110, 98)
    ]
    result = screen_weather_anomalies(
        {"rainfall_mm": 180, "temperature_c": 24},
        history,
    )
    assert result["status"] == "screening_complete"
    assert "rainfall_anomaly" in result["flags"]
    assert result["risk_level"] == "insufficient_data"
    assert result["prediction_enabled"] is False


def test_weather_screening_requires_minimum_historical_sample():
    from app.risk_screening import screen_weather_anomalies

    result = screen_weather_anomalies(
        {"rainfall_mm": 100, "temperature_c": 22},
        [{"rainfall_mm": 90, "temperature_c": 21}] * 4,
    )
    assert result["status"] == "insufficient_data"
    assert result["metrics"]["rainfall"]["status"] == "insufficient_data"
