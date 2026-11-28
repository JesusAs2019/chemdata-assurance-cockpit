"""
API Integration Tests for ChemData Sovereign Energy & AI Assurance API
Module: chemdata-assurance-cockpit
Author: ChemData & AI Consulting
"""

from fastapi.testclient import TestClient
from api import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "operational"
    assert data["provider"] == "ChemData & AI Consulting"


def test_api_assurance_evaluate_verified():
    payload = {
        "asset_id": "UK-H2-TEES01",
        "pressure_bar": 65.0,
        "temperature_c": 38.0,
        "h2_purity_pct": 99.85,
        "flow_rate_nm3h": 15000.0,
        "embrittlement_index": 0.35,
        "operator_override": False,
    }
    response = client.post("/api/v1/assurance/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["gate_status"] == "VERIFIED"
    assert len(data["payload_sha256"]) == 64


def test_api_assurance_evaluate_quarantined():
    payload = {
        "asset_id": "UK-H2-TEES01",
        "pressure_bar": 85.0,
        "temperature_c": 65.0,
        "h2_purity_pct": 99.85,
        "flow_rate_nm3h": 15000.0,
        "embrittlement_index": 0.81,
        "operator_override": False,
    }
    response = client.post("/api/v1/assurance/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["gate_status"] == "QUARANTINED"
    assert "THERMODYNAMIC_GATE_TRIP" in data["reason"]


def test_api_cdi_bna_arbitration():
    # Cleared customer
    res_ok = client.post(
        "/api/v1/cdi/arbitrate",
        json={
            "customer_id": "CUST-UK-8841",
            "mpan": "1200045892114",
            "tariff_type": "EV_DYNAMIC_OCTOPUS",
            "gdpr_consent": True,
            "psr_vulnerable": False,
            "days_since_last_contact": 45,
        },
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["arbitration_status"] == "CLEARED_FOR_SFTP_ACTIVATION"

    # PSR Vulnerable Suppression
    res_psr = client.post(
        "/api/v1/cdi/arbitrate",
        json={
            "customer_id": "CUST-UK-8842",
            "mpan": "1200045892115",
            "tariff_type": "FIXED_GREEN_2026",
            "gdpr_consent": True,
            "psr_vulnerable": True,
            "days_since_last_contact": 45,
        },
    )
    assert res_psr.status_code == 200
    assert res_psr.json()["arbitration_status"] == "SUPPRESSED_PSR_SAFEGUARD"
    