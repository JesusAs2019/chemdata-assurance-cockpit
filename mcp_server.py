"""
Phase 3: Governed JSON-RPC 2.0 Model Context Protocol (MCP) Server
Exposes deterministic ISO 14687 validation, Kimball Star Schema analytics,
and cryptographic audit lineage to enterprise AI agents without raw SQL access.
Author: ChemData & AI Consulting Ltd
"""

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from assurance_engine import SovereignAuditVault, compute_hydrogen_z_factor
from warehouse_analytics import DimensionalAssuranceWarehouse


class JsonRpcRequest(BaseModel):
    jsonrpc: str = Field(default="2.0")
    id: Optional[Any] = Field(default=None)
    method: str
    params: Optional[Dict[str, Any]] = Field(default_factory=dict)


MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "validate_hydrogen_telemetry",
        "description": (
            "Evaluates hydrogen pipeline telemetry against deterministic ISO 14687 Grade D "
            "multi-impurity thresholds, real-gas Z-factor flow checks, and dP/dt leak gates, "
            "logging an immutable SHA-256 digest to the Sovereign Audit Vault."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string", "default": "UK-H2-TEES01"},
                "pressure_bar": {"type": "number"},
                "temperature_c": {"type": "number"},
                "h2_purity_pct": {"type": "number"},
                "flow_rate_nm3h": {"type": "number"},
                "embrittlement_index": {"type": "number"},
                "co_ppmv": {"type": "number", "default": 0.04},
                "total_sulfur_ppmv": {"type": "number", "default": 0.001},
            },
            "required": [
                "asset_id",
                "pressure_bar",
                "temperature_c",
                "h2_purity_pct",
                "flow_rate_nm3h",
                "embrittlement_index",
            ],
        },
    },
    {
        "name": "query_star_schema_integrity",
        "description": (
            "Synchronizes the audit vault into the Kimball Star Schema (3 Dimensions, 1 Fact) "
            "and returns regional integrity summaries and pressure transient window metrics."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {
                    "type": "string",
                    "description": "Optional asset filter (e.g., UK-H2-TEES01)",
                }
            },
        },
    },
    {
        "name": "verify_audit_digest",
        "description": (
            "Looks up an immutable SHA-256 payload digest in the Sovereign Audit Vault "
            "to prove regulatory lineage and deterministic gate verdict."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload_sha256": {"type": "string", "minLength": 64, "maxLength": 64}
            },
            "required": ["payload_sha256"],
        },
    },
]

MCP_RESOURCES: List[Dict[str, Any]] = [
    {
        "uri": "chemdata://standards/iso-14687-grade-d",
        "name": "ISO 14687 Grade D Multi-Impurity & Thermodynamic Contract",
        "mimeType": "application/json",
        "description": "Machine-readable thresholds enforced by the Sovereign Hydrogen Assurance Gateway.",
    },
    {
        "uri": "chemdata://compliance/uk-bna-arbitration-rules",
        "name": "UK Utility BNA & CDI SFTP Arbitration Rules",
        "mimeType": "application/json",
        "description": "Declarative rules for 13-digit MPAN validation, PSR vulnerability safeguards, GDPR opt-ins, and 30-day contact fatigue.",
    },
]


def _read_resource(uri: str) -> Dict[str, Any]:
    if uri == "chemdata://standards/iso-14687-grade-d":
        return {
            "standard": "ISO 14687 Grade D / UK Sovereign Pipeline Envelope",
            "limits": {
                "h2_purity_pct_min": 99.50,
                "pressure_bar_range": [1.0, 100.0],
                "temperature_c_range": [-20.0, 85.0],
                "water_ppmv_max": 5.0,
                "total_hydrocarbons_ppmv_max": 2.0,
                "oxygen_ppmv_max": 5.0,
                "co_ppmv_max": 0.2,
                "combined_co_hcho_hcooh_ppmv_max": 0.2,
                "total_sulfur_ppmv_max": 0.004,
                "ammonia_ppmv_max": 0.1,
                "total_halogens_ppmv_max": 0.05,
                "particulates_ug_l_max": 1.0,
                "max_transient_pressure_drop_bar_per_min": -2.5,
                "real_gas_flow_tolerance_pct": 5.0,
            },
        }
    if uri == "chemdata://compliance/uk-bna-arbitration-rules":
        return {
            "framework": "UK Energy Retail BNA & Delta Lake SCD Type 2 CDI",
            "rules": [
                {"rule": "MPAN_SYNTAX", "constraint": "13-digit numeric UK electricity MPAN"},
                {"rule": "PSR_SAFEGUARD", "constraint": "Suppress outbound commercial activation if psr_vulnerable is true"},
                {"rule": "GDPR_CONSENT", "constraint": "Suppress if gdpr_consent is false"},
                {"rule": "CONTACT_FATIGUE", "constraint": "Minimum 30-day cooldown between outbound touchpoints"},
            ],
        }
    raise KeyError(f"Unknown resource URI: {uri}")


def create_mcp_router(
    vault: SovereignAuditVault,
    warehouse: DimensionalAssuranceWarehouse,
    required_api_key: Optional[str] = None,
) -> APIRouter:
    router = APIRouter(tags=["Model Context Protocol (MCP)"])

    @router.post("/mcp")
    def handle_mcp_jsonrpc(
        rpc: JsonRpcRequest,
        x_mcp_api_key: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        if required_api_key and x_mcp_api_key != required_api_key:
            raise HTTPException(status_code=401, detail="Invalid or missing X-MCP-API-Key")

        trace_id = f"mcp-{uuid.uuid4().hex[:12]}"
        method = rpc.method
        params = rpc.params or {}

        if method == "initialize":
            result = {
                "protocolVersion": "2025-03-26",
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {
                    "name": "chemdata-sovereign-energy-mcp",
                    "version": "1.3.0",
                },
            }
        elif method == "tools/list":
            result = {"tools": MCP_TOOLS}
        elif method == "resources/list":
            result = {"resources": MCP_RESOURCES}
        elif method == "resources/read":
            uri = params.get("uri", "")
            try:
                content = _read_resource(uri)
            except KeyError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": rpc.id,
                    "error": {"code": -32602, "message": str(exc)},
                }
            result = {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(content),
                    }
                ]
            }
        elif method == "tools/call":
            tool_name = params.get("name")
            args = params.get("arguments", {})

            if tool_name == "validate_hydrogen_telemetry":
                raw = dict(args)
                raw.setdefault("timestamp_utc", datetime.now(timezone.utc).isoformat())
                raw.setdefault("operator_override", False)
                digest = hashlib.sha256(
                    json.dumps(raw, sort_keys=True).encode("utf-8")
                ).hexdigest()
                status, reason = vault.evaluate_and_log(raw)
                z_val = compute_hydrogen_z_factor(
                    float(raw.get("pressure_bar", 1.0)),
                    float(raw.get("temperature_c", 20.0)),
                )
                tool_output = {
                    "trace_id": trace_id,
                    "gate_status": status,
                    "reason": reason,
                    "payload_sha256": digest,
                    "compressibility_z": z_val,
                }
            elif tool_name == "query_star_schema_integrity":
                newly_synced = warehouse.sync_from_audit_vault()
                summary = warehouse.get_regional_integrity_summary()
                asset_filter = args.get("asset_id")
                if asset_filter:
                    summary = [r for r in summary if r.get("asset_id") == asset_filter]
                tool_output = {
                    "trace_id": trace_id,
                    "newly_synced_facts": newly_synced,
                    "regional_integrity_summary": summary,
                    "pressure_transient_windows": warehouse.get_pressure_transient_window_analysis(),
                }
            elif tool_name == "verify_audit_digest":
                target_hash = str(args.get("payload_sha256", "")).strip()
                with sqlite3.connect(vault.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    row = conn.execute(
                        "SELECT audit_id, ingested_at_utc, asset_id, gate_status, reason, payload_sha256 "
                        "FROM telemetry_audit_log WHERE payload_sha256 = ? LIMIT 1",
                        (target_hash,),
                    ).fetchone()
                if row:
                    tool_output = {"trace_id": trace_id, "verified_in_vault": True, "record": dict(row)}
                else:
                    tool_output = {"trace_id": trace_id, "verified_in_vault": False, "record": None}
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": rpc.id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                }

            result = {
                "content": [{"type": "text", "text": json.dumps(tool_output)}],
                "isError": False,
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": rpc.id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

        return {"jsonrpc": "2.0", "id": rpc.id, "result": result}

    return router
