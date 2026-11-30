"""
Kimball Star Schema ETL & Enterprise SQL Analytics Engine
Module: chemdata-assurance-cockpit
Author: ChemData & AI Consulting
"""

import json
import sqlite3
from datetime import datetime
from typing import Any, Dict, List


ASSET_REFERENCE_CATALOG = {
    "UK-H2-TEES01": ("Teesside Hydrogen Cluster", "API 5L X52", 90.0),
    "UK-H2-HUMB02": ("Humber Industrial Grid", "API 5L X60", 95.0),
    "UK-H2-GRANG03": ("Grangemouth Net Zero Hub", "API 5L X52", 90.0),
    "UK-H2-SOLENT04": ("Solent Maritime Trunkline", "API 5L X65", 100.0),
}

VERDICT_REFERENCE_CATALOG = {
    ("VERIFIED", "NOMINAL_CLEARANCE"): ("NOMINAL", "ISO 14687 / UK EI Sovereign AI"),
    ("QUARANTINED", "THERMODYNAMIC_GATE_TRIP"): ("CRITICAL", "ASME B31.12 Embrittlement Envelope"),
    ("QUARANTINED", "HYDRAULIC_LOCK_ALERT"): ("CRITICAL", "IGEM/TD/1 Overpressure Protection"),
    ("QUARANTINED", "ISO_14687_PURITY_BREACH"): ("WARNING", "ISO 14687 Grade D Hydrogen Purity"),
    ("QUARANTINED", "SCHEMA_BOUNDARY_VIOLATION"): ("WARNING", "Pydantic V2 Deterministic Contract"),
}


def classify_rule_code(gate_status: str, reason: str) -> str:
    """Maps raw validation failure text into normalized warehouse rule codes."""
    if gate_status == "VERIFIED":
        return "NOMINAL_CLEARANCE"
    if "THERMODYNAMIC_GATE_TRIP" in reason:
        return "THERMODYNAMIC_GATE_TRIP"
    if "HYDRAULIC_LOCK_ALERT" in reason:
        return "HYDRAULIC_LOCK_ALERT"
    if "h2_purity_pct" in reason or "ISO" in reason:
        return "ISO_14687_PURITY_BREACH"
    return "SCHEMA_BOUNDARY_VIOLATION"


class DimensionalAssuranceWarehouse:
    """
    Transforms flat cryptographic audit logs into a Kimball Star Schema
    for enterprise BI reporting and window-function anomaly analysis.
    """

    def __init__(self, db_path: str = "sovereign_audit_vault.db") -> None:
        self.db_path = db_path
        self._initialize_star_schema()

    def _initialize_star_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dim_energy_asset (
                    asset_key INTEGER PRIMARY KEY AUTOINCREMENT,
                    asset_id TEXT NOT NULL,
                    site_region TEXT NOT NULL,
                    pipeline_grade TEXT NOT NULL,
                    max_design_pressure_bar REAL NOT NULL,
                    is_current INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS dim_gateway_verdict (
                    status_key INTEGER PRIMARY KEY AUTOINCREMENT,
                    gate_status TEXT NOT NULL,
                    rule_code TEXT NOT NULL UNIQUE,
                    severity_level TEXT NOT NULL,
                    regulatory_standard TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dim_date_hour (
                    date_key INTEGER PRIMARY KEY,
                    full_date TEXT NOT NULL,
                    hour_of_day INTEGER NOT NULL,
                    shift_window TEXT NOT NULL,
                    calendar_quarter TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS fact_telemetry_assurance (
                    fact_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_audit_id INTEGER NOT NULL UNIQUE,
                    asset_key INTEGER NOT NULL REFERENCES dim_energy_asset(asset_key),
                    status_key INTEGER NOT NULL REFERENCES dim_gateway_verdict(status_key),
                    date_key INTEGER NOT NULL REFERENCES dim_date_hour(date_key),
                    pressure_bar REAL NOT NULL,
                    temperature_c REAL NOT NULL,
                    h2_purity_pct REAL NOT NULL,
                    flow_rate_nm3h REAL NOT NULL,
                    embrittlement_index REAL NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    evaluated_at_utc TEXT NOT NULL
                );
                """
            )
            self._seed_dimensions(conn)

    def _seed_dimensions(self, conn: sqlite3.Connection) -> None:
        for asset_id, (region, grade, max_p) in ASSET_REFERENCE_CATALOG.items():
            exists = conn.execute(
                "SELECT 1 FROM dim_energy_asset WHERE asset_id = ? AND is_current = 1",
                (asset_id,),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO dim_energy_asset
                    (asset_id, site_region, pipeline_grade, max_design_pressure_bar, is_current)
                    VALUES (?, ?, ?, ?, 1)
                    """,
                    (asset_id, region, grade, max_p),
                )

        for (gate_status, rule_code), (severity, standard) in VERDICT_REFERENCE_CATALOG.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO dim_gateway_verdict
                (gate_status, rule_code, severity_level, regulatory_standard)
                VALUES (?, ?, ?, ?)
                """,
                (gate_status, rule_code, severity, standard),
            )

    def _ensure_date_hour(self, conn: sqlite3.Connection, iso_ts: str) -> int:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        date_key = int(dt.strftime("%Y%m%d%H"))
        full_date = dt.strftime("%Y-%m-%d")
        hour = dt.hour
        shift = "DAY_SHIFT" if 6 <= hour < 18 else "NIGHT_SHIFT"
        quarter = f"Q{(dt.month - 1) // 3 + 1}"

        conn.execute(
            """
            INSERT OR IGNORE INTO dim_date_hour
            (date_key, full_date, hour_of_day, shift_window, calendar_quarter)
            VALUES (?, ?, ?, ?, ?)
            """,
            (date_key, full_date, hour, shift, quarter),
        )
        return date_key

    def sync_from_audit_vault(self) -> int:
        """Incremental ETL load from telemetry_audit_log into Star Schema facts."""
        loaded_count = 0
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            table_check = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='telemetry_audit_log'"
            ).fetchone()
            if not table_check:
                return 0

            rows = conn.execute(
                """
                SELECT audit_id, ingested_at_utc, asset_id, payload_sha256,
                       gate_status, reason, raw_json
                FROM telemetry_audit_log
                WHERE audit_id NOT IN (SELECT source_audit_id FROM fact_telemetry_assurance)
                ORDER BY audit_id ASC
                """
            ).fetchall()

            for audit_id, ingested_utc, asset_id, sha256_hex, gate_status, reason, raw_json in rows:
                payload = json.loads(raw_json)
                rule_code = classify_rule_code(gate_status, reason)

                asset_row = conn.execute(
                    "SELECT asset_key FROM dim_energy_asset WHERE asset_id = ? AND is_current = 1",
                    (asset_id,),
                ).fetchone()
                if not asset_row:
                    conn.execute(
                        """
                        INSERT INTO dim_energy_asset
                        (asset_id, site_region, pipeline_grade, max_design_pressure_bar, is_current)
                        VALUES (?, 'UK National Grid', 'API 5L X52', 90.0, 1)
                        """,
                        (asset_id,),
                    )
                    asset_key = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                else:
                    asset_key = asset_row[0]

                status_key = conn.execute(
                    "SELECT status_key FROM dim_gateway_verdict WHERE rule_code = ?",
                    (rule_code,),
                ).fetchone()[0]

                date_key = self._ensure_date_hour(conn, ingested_utc)

                conn.execute(
                    """
                    INSERT INTO fact_telemetry_assurance (
                        source_audit_id, asset_key, status_key, date_key,
                        pressure_bar, temperature_c, h2_purity_pct,
                        flow_rate_nm3h, embrittlement_index, payload_sha256, evaluated_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        audit_id,
                        asset_key,
                        status_key,
                        date_key,
                        float(payload.get("pressure_bar", 0.0)),
                        float(payload.get("temperature_c", 0.0)),
                        float(payload.get("h2_purity_pct", 0.0)),
                        float(payload.get("flow_rate_nm3h", 0.0)),
                        float(payload.get("embrittlement_index", 0.0)),
                        sha256_hex,
                        ingested_utc,
                    ),
                )
                loaded_count += 1
        return loaded_count

    def get_regional_integrity_summary(self) -> List[Dict[str, Any]]:
        """Executes multi-table Star Schema aggregation across Assets and Verdicts."""
        self.sync_from_audit_vault()
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT
                    a.site_region,
                    a.asset_id,
                    a.pipeline_grade,
                    v.gate_status,
                    v.rule_code,
                    COUNT(f.fact_id) AS total_packets,
                    ROUND(AVG(f.pressure_bar), 2) AS avg_pressure_bar,
                    ROUND(AVG(f.h2_purity_pct), 3) AS avg_h2_purity_pct,
                    ROUND(MAX(f.embrittlement_index), 4) AS peak_embrittlement_index
                FROM fact_telemetry_assurance f
                JOIN dim_energy_asset a ON f.asset_key = a.asset_key AND a.is_current = 1
                JOIN dim_gateway_verdict v ON f.status_key = v.status_key
                GROUP BY a.site_region, a.asset_id, a.pipeline_grade, v.gate_status, v.rule_code
                ORDER BY total_packets DESC, a.asset_id ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def get_pressure_transient_window_analysis(self) -> List[Dict[str, Any]]:
        """
        Executes analytical SQL window functions (LAG and RANK) to detect
        rapid inter-packet pressure spikes per UK pipeline asset.
        """
        self.sync_from_audit_vault()
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                WITH ordered_telemetry AS (
                    SELECT
                        f.fact_id,
                        a.asset_id,
                        a.site_region,
                        v.gate_status,
                        f.pressure_bar,
                        f.embrittlement_index,
                        f.evaluated_at_utc,
                        LAG(f.pressure_bar) OVER (
                            PARTITION BY a.asset_id ORDER BY f.fact_id ASC
                        ) AS prev_pressure_bar,
                        RANK() OVER (
                            PARTITION BY a.asset_id ORDER BY f.embrittlement_index DESC
                        ) AS embrittlement_risk_rank
                    FROM fact_telemetry_assurance f
                    JOIN dim_energy_asset a ON f.asset_key = a.asset_key
                    JOIN dim_gateway_verdict v ON f.status_key = v.status_key
                )
                SELECT
                    fact_id,
                    asset_id,
                    site_region,
                    gate_status,
                    pressure_bar,
                    ROUND(COALESCE(pressure_bar - prev_pressure_bar, 0.0), 2) AS pressure_delta_bar,
                    embrittlement_index,
                    embrittlement_risk_rank,
                    evaluated_at_utc
                FROM ordered_telemetry
                ORDER BY fact_id DESC
                LIMIT 25
                """
            ).fetchall()
        return [dict(r) for r in rows]
    