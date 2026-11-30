"""
Unit & SQL Analytics Tests for Kimball Star Schema Warehouse
Module: chemdata-assurance-cockpit
Author: ChemData & AI Consulting
"""

import sqlite3
from datetime import datetime, timezone
from assurance_engine import SovereignAuditVault
from warehouse_analytics import DimensionalAssuranceWarehouse


def test_star_schema_etl_and_window_queries(tmp_path):
    db_path = str(tmp_path / "warehouse_test.db")
    vault = SovereignAuditVault(db_path)
    warehouse = DimensionalAssuranceWarehouse(db_path)

    # 1. Ingest nominal packet (65 bar)
    vault.evaluate_and_log(
        {
            "asset_id": "UK-H2-TEES01",
            "timestamp_utc": datetime(2026, 11, 30, 8, 15, tzinfo=timezone.utc).isoformat(),
            "pressure_bar": 65.0,
            "temperature_c": 38.0,
            "h2_purity_pct": 99.85,
            "flow_rate_nm3h": 15000.0,
            "embrittlement_index": 0.35,
            "operator_override": False,
        }
    )

    # 2. Ingest high-pressure spike packet (85 bar -> quarantined)
    vault.evaluate_and_log(
        {
            "asset_id": "UK-H2-TEES01",
            "timestamp_utc": datetime(2026, 11, 30, 9, 30, tzinfo=timezone.utc).isoformat(),
            "pressure_bar": 85.0,
            "temperature_c": 65.0,
            "h2_purity_pct": 99.85,
            "flow_rate_nm3h": 15000.0,
            "embrittlement_index": 0.81,
            "operator_override": False,
        }
    )

    synced = warehouse.sync_from_audit_vault()
    assert synced == 2

    # Idempotency check: re-running ETL loads 0 duplicates
    assert warehouse.sync_from_audit_vault() == 0

    # Verify multi-table Star Schema aggregation
    summary = warehouse.get_regional_integrity_summary()
    assert len(summary) == 2
    regions = {row["site_region"] for row in summary}
    assert "Teesside Hydrogen Cluster" in regions

    # Verify LAG() window function computes +20.0 bar pressure transient spike
    windows = warehouse.get_pressure_transient_window_analysis()
    assert len(windows) == 2
    latest = windows[0]
    assert latest["pressure_delta_bar"] == 20.0
    assert latest["embrittlement_risk_rank"] == 1


def test_star_schema_foreign_key_enforcement(tmp_path):
    db_path = str(tmp_path / "fk_test.db")
    DimensionalAssuranceWarehouse(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            conn.execute(
                """
                INSERT INTO fact_telemetry_assurance (
                    source_audit_id, asset_key, status_key, date_key,
                    pressure_bar, temperature_c, h2_purity_pct,
                    flow_rate_nm3h, embrittlement_index, payload_sha256, evaluated_at_utc
                ) VALUES (999, 9999, 1, 2026113008, 60.0, 30.0, 99.9, 10000.0, 0.2, 'abc', '2026-11-30T08:00:00+00:00')
                """
            )
            violated = False
        except sqlite3.IntegrityError:
            violated = True

    assert violated is True
    