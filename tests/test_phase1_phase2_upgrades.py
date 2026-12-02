"""
Deterministic Verification Suite for Phase 1 (SEO/Metadata) & Phase 2 (ISO 14687 / Physics Gates)
"""

import xml.etree.ElementTree as ET
from fastapi.testclient import TestClient
from api import app

client = TestClient(app)


def _nominal_telemetry() -> dict:
    return {
        "asset_id": "UK-H2-TEES01",
        "pressure_bar": 65.0,
        "temperature_c": 38.0,
        "h2_purity_pct": 99.98,
        "flow_rate_nm3h": 1250.0,
        "embrittlement_index": 0.35,
        "water_ppmv": 1.8,
        "total_hydrocarbons_ppmv": 0.5,
        "oxygen_ppmv": 1.2,
        "co_ppmv": 0.05,
        "formaldehyde_ppmv": 0.02,
        "formic_acid_ppmv": 0.01,
        "total_sulfur_ppmv": 0.001,
        "ammonia_ppmv": 0.02,
        "total_halogens_ppmv": 0.01,
        "particulates_ug_l": 0.2,
    }


def test_phase1_sitemap_xml_contains_energy_subdomain_routes():
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "application/xml" in response.headers["content-type"]

    root = ET.fromstring(response.text)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [elem.text for elem in root.findall("sm:url/sm:loc", ns)]
    assert "https://energy.chemdataai.com/" in locs
    assert "https://energy.chemdataai.com/sandbox" in locs


def test_phase1_robots_and_json_ld_schema():
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Sitemap: https://energy.chemdataai.com/sitemap.xml" in robots.text

    schema = client.get("/schema.json")
    assert schema.status_code == 200
    assert schema.json()["@type"] == "SoftwareApplication"


def test_phase2_nominal_iso14687_packet_verified_with_z_factor():
    response = client.post("/api/v1/assurance/evaluate", json=_nominal_telemetry())
    assert response.status_code == 200
    data = response.json()
    assert data["gate_status"] == "VERIFIED"
    assert 1.025 < data["compressibility_z"] < 1.05
    assert "Sulfur=0.001 ppmv" in data["reason"]


def test_phase2_sulfur_catalyst_poisoning_quarantined():
    payload = _nominal_telemetry()
    payload["total_sulfur_ppmv"] = 0.012  # Exceeds 0.004 ppmv ISO 14687 limit
    response = client.post("/api/v1/assurance/evaluate", json=payload)
    data = response.json()
    assert data["gate_status"] == "QUARANTINED"
    assert "total_sulfur_ppmv" in data["reason"]


def test_phase2_combined_carbon_oxides_sum_quarantined():
    payload = _nominal_telemetry()
    # Each individually <= 0.20 ppmv, combined sum = 0.27 ppmv > 0.20 ppmv
    payload["co_ppmv"] = 0.12
    payload["formaldehyde_ppmv"] = 0.09
    payload["formic_acid_ppmv"] = 0.06
    response = client.post("/api/v1/assurance/evaluate", json=payload)
    data = response.json()
    assert data["gate_status"] == "QUARANTINED"
    assert "ISO14687_CATALYST_POISONING" in data["reason"]


def test_phase2_transient_pressure_drop_leak_alert_quarantined():
    payload = _nominal_telemetry()
    payload["previous_pressure_bar"] = 72.0
    payload["pressure_bar"] = 65.0
    payload["delta_seconds"] = 60.0  # -7.0 bar/min exceeds -2.5 bar/min threshold
    response = client.post("/api/v1/assurance/evaluate", json=payload)
    data = response.json()
    assert data["gate_status"] == "QUARANTINED"
    assert data["pressure_rate_bar_per_min"] == -7.0
    assert "TRANSIENT_LEAK_ALERT" in data["reason"]


def test_phase2_z_factor_volumetric_flow_mismatch_quarantined():
    payload = _nominal_telemetry()
    # At 65 bar, 38 C, Z ~ 1.039 -> expected actual flow ~ 23.05 m3/h
    payload["actual_volumetric_flow_m3h"] = 35.0
    response = client.post("/api/v1/assurance/evaluate", json=payload)
    data = response.json()
    assert data["gate_status"] == "QUARANTINED"
    assert "REAL_GAS_FLOW_MISMATCH" in data["reason"]
    
