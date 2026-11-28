"""
Unit & Integration Test Suite for Sovereign Industrial Assurance Gateway
Module: chemdata-assurance-cockpit
Author: ChemData & AI Consulting
"""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
import pytest
from assurance_engine import SovereignAuditVault


@pytest.fixture
def temp_vault(tmp_path):
    """Provides an isolated temporary SQLite audit vault per test."""
    db_file = tmp_path / "test_sovereign_vault.db"
    return SovereignAuditVault(str(db_file))


def test_nominal_payload_verified(temp_vault):
    """Nominal hydrogen pipeline telemetry passes all physical and thermodynamic checks."""
    payload = {
        "asset_id": "UK-H2-TEES01",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pressure_bar": 65.0,
        "temperature_c": 38.0,
        "h2_purity_pct": 99.85,
        "flow_rate_nm3h": 15000.0,
        "embrittlement_index": 0.35,
        "operator_override": False,
    }
    status, reason = temp_vault.evaluate_and_log(payload)
    assert status == "VERIFIED"
    assert "Passed deterministic gate" in reason


def test_thermodynamic_embrittlement_trip(temp_vault):
    """High pressure + elevated temperature + high embrittlement index must quarantine."""
    payload = {
        "asset_id": "UK-H2-TEES01",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pressure_bar": 85.0,
        "temperature_c": 65.0,
        "h2_purity_pct": 99.85,
        "flow_rate_nm3h": 15000.0,
        "embrittlement_index": 0.81,
        "operator_override": False,
    }
    status, reason = temp_vault.evaluate_and_log(payload)
    assert status == "QUARANTINED"
    assert "THERMODYNAMIC_GATE_TRIP" in reason


def test_iso_purity_floor_violation(temp_vault):
    """Hydrogen purity below ISO 14687 Grade D (99.50%) must be rejected at the gateway."""
    payload = {
        "asset_id": "UK-H2-HUMB02",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pressure_bar": 52.0,
        "temperature_c": 28.0,
        "h2_purity_pct": 98.90,
        "flow_rate_nm3h": 12000.0,
        "embrittlement_index": 0.25,
        "operator_override": False,
    }
    status, reason = temp_vault.evaluate_and_log(payload)
    assert status == "QUARANTINED"
    assert "h2_purity_pct" in reason


def test_hydraulic_lock_overpressurization(temp_vault):
    """Static zero-flow line exceeding 90 bar triggers hydraulic lock quarantine."""
    payload = {
        "asset_id": "UK-H2-GRANG03",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pressure_bar": 94.0,
        "temperature_c": 30.0,
        "h2_purity_pct": 99.90,
        "flow_rate_nm3h": 0.0,
        "embrittlement_index": 0.30,
        "operator_override": False,
    }
    status, reason = temp_vault.evaluate_and_log(payload)
    assert status == "QUARANTINED"
    assert "HYDRAULIC_LOCK_ALERT" in reason


def test_cryptographic_audit_ledger_integrity(temp_vault):
    """Verifies that SQLite records exact deterministic SHA-256 digests of evaluated payloads."""
    payload = {
        "asset_id": "UK-H2-SOLENT04",
        "timestamp_utc": "2026-11-28T00:00:00+00:00",
        "pressure_bar": 60.0,
        "temperature_c": 32.0,
        "h2_purity_pct": 99.92,
        "flow_rate_nm3h": 18000.0,
        "embrittlement_index": 0.22,
        "operator_override": False,
    }
    expected_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    temp_vault.evaluate_and_log(payload)

    with sqlite3.connect(temp_vault.db_path) as conn:
        row = conn.execute(
            "SELECT asset_id, payload_sha256, gate_status FROM telemetry_audit_log"
        ).fetchone()

    assert row is not None
    assert row[0] == "UK-H2-SOLENT04"
    assert row[1] == expected_hash
    assert row[2] == "VERIFIED"
    