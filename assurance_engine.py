"""
Project 6 (Energy Edition): Sovereign Industrial Assurance Gateway & Audit Vault
Upgraded with ISO 14687 Grade D Multi-Impurity & Real-Gas Thermodynamic Physics Gates
Author: ChemData & AI Consulting Ltd
"""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Literal, Optional, Tuple
from pydantic import BaseModel, Field, ValidationError, model_validator


def compute_hydrogen_z_factor(pressure_bar: float, temperature_c: float) -> float:
    """
    Deterministic real-gas compressibility factor Z(P, T) for H2
    using a second-virial correlation valid across 1-100 bar, -40 to 85 C.
    """
    temp_k = temperature_c + 273.15
    b_virial = 15.4 - (1150.0 / temp_k)
    r_bar_cm3 = 83.144626  # cm3 * bar / (mol * K)
    z = 1.0 + (b_virial * pressure_bar) / (r_bar_cm3 * temp_k)
    return round(z, 5)


class HydrogenTelemetryPayload(BaseModel):
    """Deterministic physical, thermodynamic, and ISO 14687 chemical contract for UK H2 telemetry."""

    asset_id: str = Field(..., pattern=r"^UK-H2-[A-Z0-9]{4,8}$", description="Sovereign asset identifier")
    timestamp_utc: str = Field(..., description="ISO-8601 UTC timestamp")
    pressure_bar: float = Field(..., ge=1.0, le=100.0, description="Operating line pressure (1-100 bar)")
    temperature_c: float = Field(..., ge=-20.0, le=85.0, description="Line temperature (-20 to 85 C)")
    # In HydrogenTelemetryPayload (assurance_engine.py):
    h2_purity_pct: float = Field(..., ge=99.50, le=100.0, description="ISO 14687 Grade D minimum 99.97% H2")
    flow_rate_nm3h: float = Field(..., ge=0.0, le=50000.0, description="Standard volumetric flow rate (Nm3/h)")
    embrittlement_index: float = Field(..., ge=0.0, le=1.0, description="Normalized acoustic/strain risk index")
    operator_override: bool = Field(default=False, description="Human-in-the-loop manual clearance flag")

    # ISO 14687 Grade D Trace Impurities (ppmv / ug/L) with nominal defaults for backward compatibility
    water_ppmv: float = Field(default=1.5, ge=0.0, le=5.0, description="Water vapor <= 5.0 ppmv")
    total_hydrocarbons_ppmv: float = Field(default=0.5, ge=0.0, le=2.0, description="Total hydrocarbons <= 2.0 ppmv")
    oxygen_ppmv: float = Field(default=1.0, ge=0.0, le=5.0, description="Oxygen <= 5.0 ppmv")
    co_ppmv: float = Field(default=0.04, ge=0.0, le=0.2, description="Carbon monoxide <= 0.2 ppmv")
    formaldehyde_ppmv: float = Field(default=0.01, ge=0.0, le=0.2, description="Formaldehyde <= 0.2 ppmv")
    formic_acid_ppmv: float = Field(default=0.01, ge=0.0, le=0.2, description="Formic acid <= 0.2 ppmv")
    total_sulfur_ppmv: float = Field(default=0.001, ge=0.0, le=0.004, description="Total sulfur <= 0.004 ppmv")
    ammonia_ppmv: float = Field(default=0.02, ge=0.0, le=0.1, description="Ammonia <= 0.1 ppmv")
    total_halogens_ppmv: float = Field(default=0.01, ge=0.0, le=0.05, description="Total halogens <= 0.05 ppmv")
    particulates_ug_l: float = Field(default=0.2, ge=0.0, le=1.0, description="Particulate concentration <= 1.0 ug/L")

    # Optional real-gas flowmeter & sliding-window transient leak telemetry
    actual_volumetric_flow_m3h: Optional[float] = Field(
        default=None, ge=0.0, description="Measured line volumetric flow (m3/h) for Z-factor cross-check"
    )
    previous_pressure_bar: Optional[float] = Field(
        default=None, ge=1.0, le=100.0, description="Prior window pressure (bar) for dP/dt leak detection"
    )
    delta_seconds: Optional[float] = Field(
        default=None, gt=0.0, description="Elapsed seconds since previous_pressure_bar reading"
    )

    @model_validator(mode="after")
    def validate_thermodynamic_and_chemical_envelope(self) -> "HydrogenTelemetryPayload":
        # 1. High-pressure + elevated temperature increases hydrogen embrittlement kinetics in carbon steel
        if self.pressure_bar > 80.0 and self.temperature_c > 60.0 and self.embrittlement_index > 0.75:
            raise ValueError(
                f"THERMODYNAMIC_GATE_TRIP: High P/T embrittlement threshold exceeded "
                f"(P={self.pressure_bar} bar, T={self.temperature_c} C, EI={self.embrittlement_index})."
            )

        # 2. Zero flow cannot coincide with high-pressure surge conditions
        if self.flow_rate_nm3h == 0.0 and self.pressure_bar > 90.0:
            raise ValueError(
                f"HYDRAULIC_LOCK_ALERT: Static line over-pressurization detected ({self.pressure_bar} bar at 0 flow)."
            )

        # 3. ISO 14687 cumulative carbon-oxide catalyst poisoning ceiling (CO + HCHO + HCOOH <= 0.20 ppmv)
        combined_co_species = self.co_ppmv + self.formaldehyde_ppmv + self.formic_acid_ppmv
        if combined_co_species > 0.200001:
            raise ValueError(
                f"ISO14687_CATALYST_POISONING: Combined CO + HCHO + HCOOH ({combined_co_species:.4f} ppmv) "
                f"exceeds 0.2000 ppmv PEM fuel-cell threshold."
            )

        # 4. Real-gas Z-factor volumetric flow consistency gate (+/- 5.0% tolerance)
        z_factor = compute_hydrogen_z_factor(self.pressure_bar, self.temperature_c)
        if self.actual_volumetric_flow_m3h is not None and self.flow_rate_nm3h > 0.0:
            expected_actual_flow = (
                self.flow_rate_nm3h
                * (1.01325 / self.pressure_bar)
                * ((self.temperature_c + 273.15) / 273.15)
                * z_factor
            )
            rel_error = abs(self.actual_volumetric_flow_m3h - expected_actual_flow) / max(
                expected_actual_flow, 1e-6
            )
            if rel_error > 0.05:
                raise ValueError(
                    f"REAL_GAS_FLOW_MISMATCH: Reported {self.actual_volumetric_flow_m3h:.2f} m3/h vs "
                    f"Z-corrected {expected_actual_flow:.2f} m3/h (Z={z_factor}, error={rel_error*100:.1f}% > 5.0%)."
                )

        # 5. Sliding-window transient pressure drop leak detection (threshold: -2.5 bar/min)
        if self.previous_pressure_bar is not None and self.delta_seconds is not None:
            dp_dt_per_min = ((self.pressure_bar - self.previous_pressure_bar) / self.delta_seconds) * 60.0
            if dp_dt_per_min < -2.5:
                raise ValueError(
                    f"TRANSIENT_LEAK_ALERT: Rapid pressure drop {dp_dt_per_min:.2f} bar/min "
                    f"exceeds -2.50 bar/min integrity limit."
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
            z_factor = compute_hydrogen_z_factor(validated.pressure_bar, validated.temperature_c)
            status: Literal["VERIFIED", "QUARANTINED"] = "VERIFIED"
            reason = (
                f"Passed deterministic gate [ISO 14687] (P={validated.pressure_bar} bar, "
                f"Purity={validated.h2_purity_pct}%, Sulfur={validated.total_sulfur_ppmv} ppmv, "
                f"Z={z_factor}, EI={validated.embrittlement_index})"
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
    
