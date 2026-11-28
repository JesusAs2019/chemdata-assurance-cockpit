"""
Project 6 (Energy Edition): Sovereign Industrial Assurance Gateway & Audit Vault
Author: ChemData & AI Consulting Ltd
"""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Literal, Tuple
from pydantic import BaseModel, Field, ValidationError, model_validator


class HydrogenTelemetryPayload(BaseModel):
    """Deterministic physical and thermodynamic contract for UK H2 pipeline telemetry."""

    asset_id: str = Field(..., pattern=r"^UK-H2-[A-Z0-9]{4,8}$", description="Sovereign asset identifier")
    timestamp_utc: str = Field(..., description="ISO-8601 UTC timestamp")
    pressure_bar: float = Field(..., ge=1.0, le=100.0, description="Operating line pressure (1-100 bar)")
    temperature_c: float = Field(..., ge=-20.0, le=85.0, description="Line temperature (-20 to 85 C)")
    h2_purity_pct: float = Field(..., ge=99.50, le=100.0, description="ISO 14687 Grade D minimum 99.5% H2")
    flow_rate_nm3h: float = Field(..., ge=0.0, le=50000.0, description="Volumetric flow rate (Nm3/h)")
    embrittlement_index: float = Field(..., ge=0.0, le=1.0, description="Normalized acoustic/strain risk index")
    operator_override: bool = Field(default=False, description="Human-in-the-loop manual clearance flag")

    @model_validator(mode="after")
    def validate_thermodynamic_envelope(self) -> "HydrogenTelemetryPayload":
        # High-pressure + elevated temperature increases hydrogen embrittlement kinetics in carbon steel
        if self.pressure_bar > 80.0 and self.temperature_c > 60.0 and self.embrittlement_index > 0.75:
            raise ValueError(
                f"THERMODYNAMIC_GATE_TRIP: High P/T embrittlement threshold exceeded "
                f"(P={self.pressure_bar} bar, T={self.temperature_c} C, EI={self.embrittlement_index})."
            )
        # Zero flow cannot coincide with high-pressure surge conditions
        if self.flow_rate_nm3h == 0.0 and self.pressure_bar > 90.0:
            raise ValueError(
                f"HYDRAULIC_LOCK_ALERT: Static line over-pressurization detected ({self.pressure_bar} bar at 0 flow)."
            )
        return self


class SovereignAuditVault:
    """Local on-premise SQLite ledger ensuring full regulatory lineage and SHA-256 payload hashing."""

    def __init__(self, db_path: str = "sovereign_audit_vault.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS telemetry_audit_log (
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ingested_at_utc TEXT NOT NULL,
                    asset_id TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    gate_status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    raw_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def evaluate_and_log(self, raw_payload: dict) -> Tuple[Literal["VERIFIED", "QUARANTINED"], str]:
        ingested_at = datetime.now(timezone.utc).isoformat()
        serialized = json.dumps(raw_payload, sort_keys=True)
        payload_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        asset_id = str(raw_payload.get("asset_id", "UNKNOWN"))

        try:
            validated = HydrogenTelemetryPayload(**raw_payload)
            status: Literal["VERIFIED", "QUARANTINED"] = "VERIFIED"
            reason = (
                f"Passed deterministic gate (P={validated.pressure_bar} bar, "
                f"Purity={validated.h2_purity_pct}%, EI={validated.embrittlement_index})"
            )
        except ValidationError as exc:
            status = "QUARANTINED"
            first_err = exc.errors()[0]
            loc = ".".join(str(x) for x in first_err.get("loc", ["model"]))
            reason = f"[{loc}] {first_err.get('msg')}"

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO telemetry_audit_log
                (ingested_at_utc, asset_id, payload_sha256, gate_status, reason, raw_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ingested_at, asset_id, payload_hash, status, reason, serialized),
            )
            conn.commit()

        return status, reason
    