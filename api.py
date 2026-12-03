"""
Sovereign Energy Data Engineering & Industrial Assurance API
Module: chemdata-assurance-cockpit
Author: ChemData & AI Consulting
"""

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from assurance_engine import SovereignAuditVault, compute_hydrogen_z_factor
from seo_artifacts import JSON_LD_SCHEMA, ROBOTS_TXT, SITEMAP_XML
from warehouse_analytics import DimensionalAssuranceWarehouse

app = FastAPI(
    title="ChemData Sovereign Energy & AI Assurance API",
    description=(
        "Deterministic physical validation gateway for UK hydrogen infrastructure and "
        "regulatory BNA/CDI arbitration engine. Engineered by ChemData & AI Consulting."
    ),
    version="1.2.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Enable CORS for chemdataai.com, energy.chemdataai.com, Lovable previews, and local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://chemdataai.com",
        "https://www.chemdataai.com",
        "https://energy.chemdataai.com",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8501",
    ],
    allow_origin_regex=r"https://.*\.lovable\.(app|dev)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

vault = SovereignAuditVault("sovereign_audit_vault.db")
warehouse = DimensionalAssuranceWarehouse("sovereign_audit_vault.db")


# ---------------------------------------------------------------------------
# Request & Response Contracts
# ---------------------------------------------------------------------------

class TelemetryEvaluateRequest(BaseModel):
    asset_id: str = Field(default="UK-H2-TEES01", description="Sovereign asset identifier")
    pressure_bar: float = Field(..., description="Operating line pressure in bar")
    temperature_c: float = Field(..., description="Line temperature in Celsius")
    h2_purity_pct: float = Field(..., description="Hydrogen purity percentage (ISO 14687)")
    flow_rate_nm3h: float = Field(..., description="Volumetric flow rate in Nm3/h")
    embrittlement_index: float = Field(..., description="Normalized acoustic/strain risk index")
    operator_override: bool = Field(default=False, description="Manual operator override flag")

    # Optional ISO 14687 Grade D Trace Impurities (ppmv / ug/L)
    water_ppmv: float = Field(default=1.5, description="Water vapor in ppmv (limit <= 5.0)")
    total_hydrocarbons_ppmv: float = Field(default=0.5, description="Total hydrocarbons in ppmv (limit <= 2.0)")
    oxygen_ppmv: float = Field(default=1.0, description="Oxygen in ppmv (limit <= 5.0)")
    co_ppmv: float = Field(default=0.04, description="Carbon monoxide in ppmv (limit <= 0.2)")
    formaldehyde_ppmv: float = Field(default=0.01, description="Formaldehyde in ppmv (limit <= 0.2)")
    formic_acid_ppmv: float = Field(default=0.01, description="Formic acid in ppmv (limit <= 0.2)")
    total_sulfur_ppmv: float = Field(default=0.001, description="Total sulfur in ppmv (limit <= 0.004)")
    ammonia_ppmv: float = Field(default=0.02, description="Ammonia in ppmv (limit <= 0.1)")
    total_halogens_ppmv: float = Field(default=0.01, description="Total halogens in ppmv (limit <= 0.05)")
    particulates_ug_l: float = Field(default=0.2, description="Particulates in ug/L (limit <= 1.0)")

    # Optional Real-Gas Flow & Transient Pressure-Drop Fields
    actual_volumetric_flow_m3h: Optional[float] = Field(
        default=None, description="Measured actual volumetric flow in m3/h"
    )
    previous_pressure_bar: Optional[float] = Field(
        default=None, description="Prior window pressure in bar for dP/dt check"
    )
    delta_seconds: Optional[float] = Field(
        default=None, description="Elapsed seconds since previous_pressure_bar"
    )


class TelemetryEvaluateResponse(BaseModel):
    gate_status: Literal["VERIFIED", "QUARANTINED"]
    reason: str
    payload_sha256: str
    evaluated_at_utc: str
    asset_id: str
    compressibility_z: float
    pressure_rate_bar_per_min: Optional[float] = None


class CdiArbitrationRequest(BaseModel):
    customer_id: str = Field(..., min_length=3, description="Unique energy account identifier")
    mpan: str = Field(..., description="13-digit UK Electricity Meter Point Administration Number")
    tariff_type: str = Field(..., description="Active customer energy tariff code")
    gdpr_consent: bool = Field(..., description="Explicit GDPR marketing opt-in flag")
    psr_vulnerable: bool = Field(..., description="Priority Services Register vulnerability flag")
    days_since_last_contact: int = Field(..., ge=0, description="Days elapsed since last outbound touchpoint")


class CdiArbitrationResponse(BaseModel):
    customer_id: str
    arbitration_status: Literal[
        "CLEARED_FOR_SFTP_ACTIVATION",
        "REJECTED_SCHEMA_CONTRACT",
        "SUPPRESSED_PSR_SAFEGUARD",
        "SUPPRESSED_GDPR_OPT_OUT",
        "SUPPRESSED_FATIGUE_COOLDOWN",
    ]
    cdc_hash_diff: str
    sftp_manifest: Dict[str, Any]


# ---------------------------------------------------------------------------
# Phase 1: System Health & SEO Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", tags=["System"])
def health_check() -> Dict[str, str]:
    """Verifies sovereign API uptime and local vault availability."""
    return {
        "status": "operational",
        "provider": "ChemData & AI Consulting",
        "sovereignty_mode": "UK_ON_PREMISE_READY",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/sitemap.xml", include_in_schema=False)
def get_sitemap() -> Response:
    return Response(content=SITEMAP_XML, media_type="application/xml")


@app.get("/robots.txt", include_in_schema=False)
def get_robots() -> Response:
    return Response(content=ROBOTS_TXT, media_type="text/plain")


@app.get("/schema.json", tags=["SEO"])
def get_json_ld() -> Dict[str, Any]:
    return JSON_LD_SCHEMA


# ---------------------------------------------------------------------------
# Phase 2: Sovereign Assurance Gateway & Warehouse Endpoints
# ---------------------------------------------------------------------------

@app.post(
    "/api/v1/assurance/evaluate",
    response_model=TelemetryEvaluateResponse,
    tags=["Sovereign Assurance Gateway"],
)
def evaluate_hydrogen_telemetry(payload: TelemetryEvaluateRequest) -> TelemetryEvaluateResponse:
    """
    Evaluates incoming hydrogen pipeline telemetry against deterministic physical,
    thermodynamic (Z-factor, dP/dt), and ISO 14687 multi-impurity boundary conditions,
    and logs the SHA-256 digest to the vault.
    """
    raw_dict = payload.model_dump()
    raw_dict["timestamp_utc"] = datetime.now(timezone.utc).isoformat()

    serialized = json.dumps(raw_dict, sort_keys=True)
    payload_sha256 = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    status, reason = vault.evaluate_and_log(raw_dict)

    z_factor = compute_hydrogen_z_factor(payload.pressure_bar, payload.temperature_c)
    dp_dt: Optional[float] = None
    if payload.previous_pressure_bar is not None and payload.delta_seconds and payload.delta_seconds > 0:
        dp_dt = round(((payload.pressure_bar - payload.previous_pressure_bar) / payload.delta_seconds) * 60.0, 4)

    return TelemetryEvaluateResponse(
        gate_status=status,
        reason=reason,
        payload_sha256=payload_sha256,
        evaluated_at_utc=raw_dict["timestamp_utc"],
        asset_id=payload.asset_id,
        compressibility_z=z_factor,
        pressure_rate_bar_per_min=dp_dt,
    )


@app.get("/api/v1/assurance/ledger", tags=["Sovereign Assurance Gateway"])
def get_audit_ledger(limit: int = 50) -> Dict[str, Any]:
    """Returns summary integrity metrics and the latest cryptographic audit records."""
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=400, detail="Limit must be between 1 and 500.")

    with sqlite3.connect(vault.db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM telemetry_audit_log ORDER BY audit_id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    records: List[Dict[str, Any]] = []
    verified = 0
    quarantined = 0

    for row in rows:
        if row["gate_status"] == "VERIFIED":
            verified += 1
        else:
            quarantined += 1
        records.append(
            {
                "audit_id": row["audit_id"],
                "ingested_at_utc": row["ingested_at_utc"],
                "asset_id": row["asset_id"],
                "gate_status": row["gate_status"],
                "payload_sha256": row["payload_sha256"],
                "reason": row["reason"],
                "telemetry": json.loads(row["raw_json"]),
            }
        )

    total = len(records)
    integrity_rate = round((verified / total) * 100.0, 2) if total > 0 else 100.0

    return {
        "metrics": {
            "total_evaluated": total,
            "verified_count": verified,
            "quarantined_count": quarantined,
            "deterministic_integrity_rate_pct": integrity_rate,
        },
        "records": records,
    }


@app.get("/api/v1/warehouse/analytics", tags=["Enterprise Star Schema Warehouse"])
def get_warehouse_star_schema_analytics() -> Dict[str, Any]:
    """
    Synchronizes raw audit vault logs into the Kimball Star Schema
    (fact_telemetry_assurance + dim_energy_asset + dim_gateway_verdict + dim_date_hour)
    and executes multi-table aggregations and SQL window functions.
    """
    newly_loaded = warehouse.sync_from_audit_vault()
    return {
        "warehouse_model": "Kimball Star Schema (3 Dimensions, 1 Fact)",
        "newly_synced_facts": newly_loaded,
        "regional_integrity_summary": warehouse.get_regional_integrity_summary(),
        "pressure_transient_windows": warehouse.get_pressure_transient_window_analysis(),
    }


@app.post(
    "/api/v1/cdi/arbitrate",
    response_model=CdiArbitrationResponse,
    tags=["Lakehouse CDI & BNA Engine"],
)
def arbitrate_customer_activation(record: CdiArbitrationRequest) -> CdiArbitrationResponse:
    """
    Computes deterministic SHA-256 CDC hash_diff for Delta Lake SCD Type 2 tracking,
    enforces UK energy BNA compliance rules, and generates an SFTP delivery manifest.
    """
    cdc_source = f"{record.customer_id}|{record.mpan}|{record.tariff_type}|{record.gdpr_consent}|{record.psr_vulnerable}"
    cdc_hash_diff = hashlib.sha256(cdc_source.encode("utf-8")).hexdigest()

    if not (record.mpan.isdigit() and len(record.mpan) == 13):
        verdict = "REJECTED_SCHEMA_CONTRACT"
    elif record.psr_vulnerable:
        verdict = "SUPPRESSED_PSR_SAFEGUARD"
    elif not record.gdpr_consent:
        verdict = "SUPPRESSED_GDPR_OPT_OUT"
    elif record.days_since_last_contact < 30:
        verdict = "SUPPRESSED_FATIGUE_COOLDOWN"
    else:
        verdict = "CLEARED_FOR_SFTP_ACTIVATION"

    manifest_payload = {
        "batch_id": f"BNA-{uuid.uuid4().hex[:10].upper()}",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "provider": "ChemData & AI Consulting",
        "customer_id": record.customer_id,
        "arbitration_verdict": verdict,
        "eligible_record_count": 1 if verdict == "CLEARED_FOR_SFTP_ACTIVATION" else 0,
        "cdc_hash_diff": cdc_hash_diff,
    }
    manifest_checksum = hashlib.sha256(
        json.dumps(manifest_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    manifest_payload["sha256_manifest_checksum"] = manifest_checksum

    return CdiArbitrationResponse(
        customer_id=record.customer_id,
        arbitration_status=verdict,
        cdc_hash_diff=cdc_hash_diff,
        sftp_manifest=manifest_payload,
    )

import os
from mcp_server import create_mcp_router
from edge_merkle_engine import create_edge_merkle_router

# Phase 3: Governed JSON-RPC 2.0 MCP Server Endpoint
app.include_router(
    create_mcp_router(
        vault=vault,
        warehouse=warehouse,
        required_api_key=os.getenv("MCP_API_KEY"),
    )
)

# Phase 4: OT Edge Streaming Simulation & Merkle-Tree Batch Provenance
app.include_router(
    create_edge_merkle_router(
        vault=vault,
        warehouse=warehouse,
    )
)
