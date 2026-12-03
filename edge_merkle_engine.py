"""
Phase 4: OT Edge SCADA/PLC Streaming Simulation & Merkle-Tree Batch Provenance
Generates realistic edge telemetry batches across UK hydrogen clusters (including
controlled fault injections), evaluates each packet through the Sovereign Audit
Vault, syncs the Kimball Star Schema, and seals a cryptographic SHA-256 Merkle Root
with inclusion proofs for regulatory audit attestation.
Author: ChemData & AI Consulting Ltd
"""

import hashlib
import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field
from assurance_engine import SovereignAuditVault
from warehouse_analytics import DimensionalAssuranceWarehouse

UK_EDGE_ASSETS = [
    {"asset_id": "UK-H2-TEES01", "base_p": 65.0, "base_t": 38.0, "base_flow": 15000.0},
    {"asset_id": "UK-H2-HUMBER02", "base_p": 72.0, "base_t": 41.0, "base_flow": 22000.0},
    {"asset_id": "UK-H2-GRANG03", "base_p": 58.0, "base_t": 34.0, "base_flow": 14000.0},
    {"asset_id": "UK-H2-SOLENT04", "base_p": 61.0, "base_t": 32.0, "base_flow": 18000.0},
]


class EdgeStreamBatchRequest(BaseModel):
    batch_size: int = Field(default=8, ge=2, le=64)
    fault_mode: Literal[
        "NONE",
        "MIXED_REALISTIC",
        "TRANSIENT_LEAK",
        "SULFUR_CONTAMINATION",
        "EMBRITTLEMENT_SURGE",
    ] = Field(default="MIXED_REALISTIC")
    seed: Optional[int] = Field(default=42)


class MerkleVerifyRequest(BaseModel):
    leaf_sha256: str = Field(..., min_length=64, max_length=64)
    merkle_root: str = Field(..., min_length=64, max_length=64)
    proof: List[Dict[str, str]]


def _sha256_pair(left_hex: str, right_hex: str) -> str:
    combined = bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    return hashlib.sha256(combined).hexdigest()


def build_merkle_tree(leaf_hashes: List[str]) -> Dict[str, Any]:
    """Builds a binary SHA-256 Merkle tree and returns root + inclusion proofs per leaf."""
    if not leaf_hashes:
        empty_root = hashlib.sha256(b"").hexdigest()
        return {"merkle_root": empty_root, "leaf_count": 0, "proofs": []}

    levels: List[List[str]] = [list(leaf_hashes)]
    while len(levels[-1]) > 1:
        current = levels[-1]
        if len(current) % 2 == 1:
            current = current + [current[-1]]
        next_level = [
            _sha256_pair(current[i], current[i + 1]) for i in range(0, len(current), 2)
        ]
        levels.append(next_level)

    merkle_root = levels[-1][0]
    proofs: List[List[Dict[str, str]]] = []

    for leaf_idx in range(len(leaf_hashes)):
        idx = leaf_idx
        branch: List[Dict[str, str]] = []
        for level in levels[:-1]:
            padded = level if len(level) % 2 == 0 else level + [level[-1]]
            if idx % 2 == 0:
                branch.append({"position": "right", "hash": padded[idx + 1]})
            else:
                branch.append({"position": "left", "hash": padded[idx - 1]})
            idx //= 2
        proofs.append(branch)

    return {
        "merkle_root": merkle_root,
        "leaf_count": len(leaf_hashes),
        "tree_depth": len(levels),
        "proofs": proofs,
    }


def verify_merkle_inclusion(
    leaf_sha256: str, merkle_root: str, proof: List[Dict[str, str]]
) -> bool:
    """Deterministically verifies a single telemetry packet against a sealed batch Merkle Root."""
    computed = leaf_sha256.lower().strip()
    for step in proof:
        sibling = step.get("hash", "").lower().strip()
        pos = step.get("position")
        if pos == "right":
            computed = _sha256_pair(computed, sibling)
        elif pos == "left":
            computed = _sha256_pair(sibling, computed)
        else:
            return False
    return computed == merkle_root.lower().strip()


def simulate_ot_edge_batch(
    vault: SovereignAuditVault,
    warehouse: DimensionalAssuranceWarehouse,
    batch_size: int = 8,
    fault_mode: str = "MIXED_REALISTIC",
    seed: Optional[int] = 42,
) -> Dict[str, Any]:
    rng = random.Random(seed)
    base_time = datetime.now(timezone.utc)
    batch_id = f"EDGE-BATCH-{uuid.uuid4().hex[:10].upper()}"

    evaluated_packets: List[Dict[str, Any]] = []
    leaf_hashes: List[str] = []

    for i in range(batch_size):
        asset_spec = UK_EDGE_ASSETS[i % len(UK_EDGE_ASSETS)]
        ts = (base_time + timedelta(seconds=i * 15)).isoformat()

        nominal_p = round(asset_spec["base_p"] + rng.uniform(-0.8, 0.8), 2)
        pressure = nominal_p
        temp = round(asset_spec["base_t"] + rng.uniform(-0.6, 0.6), 2)
        purity = round(99.97 + rng.uniform(-0.02, 0.02), 4)
        flow = round(asset_spec["base_flow"] + rng.uniform(-120.0, 120.0), 2)
        ei = round(0.32 + rng.uniform(-0.04, 0.06), 3)
        co_ppmv = round(0.04 + rng.uniform(0.0, 0.02), 4)
        sulfur_ppmv = round(0.001 + rng.uniform(0.0, 0.0005), 5)
        extra_fields: Dict[str, Any] = {}

        inject_fault = False
        if fault_mode == "MIXED_REALISTIC" and i in (batch_size // 3, (2 * batch_size) // 3):
            inject_fault = True
        elif fault_mode != "NONE" and fault_mode != "MIXED_REALISTIC" and i == batch_size - 1:
            inject_fault = True

        if inject_fault:
            mode_choice = (
                rng.choice(["TRANSIENT_LEAK", "SULFUR_CONTAMINATION", "EMBRITTLEMENT_SURGE"])
                if fault_mode == "MIXED_REALISTIC"
                else fault_mode
            )
            if mode_choice == "TRANSIENT_LEAK":
                # Sudden pressure collapse > 2.5 bar/min threshold & low-pressure floor breach
                pressure = 0.5
                extra_fields["pressure_drop_bar_per_min"] = -4.2
            elif mode_choice == "SULFUR_CONTAMINATION":
                # Exceeds ISO 14687 Grade D 0.004 ppmv sulfur cap
                sulfur_ppmv = 0.0095
            elif mode_choice == "EMBRITTLEMENT_SURGE":
                # Exceeds 0.75 API 5L metallurgical embrittlement threshold
                ei = 0.84

        packet = {
            "asset_id": asset_spec["asset_id"],
            "timestamp_utc": ts,
            "pressure_bar": pressure,
            "temperature_c": temp,
            "h2_purity_pct": purity,
            "flow_rate_nm3h": flow,
            "embrittlement_index": ei,
            "co_ppmv": co_ppmv,
            "total_sulfur_ppmv": sulfur_ppmv,
            "operator_override": False,
            **extra_fields,
        }

        leaf_digest = hashlib.sha256(
            json.dumps(packet, sort_keys=True).encode("utf-8")
        ).hexdigest()
        status, reason = vault.evaluate_and_log(packet)

        leaf_hashes.append(leaf_digest)
        evaluated_packets.append(
            {
                "sequence_index": i,
                "asset_id": packet["asset_id"],
                "timestamp_utc": ts,
                "pressure_bar": pressure,
                "h2_purity_pct": purity,
                "embrittlement_index": ei,
                "total_sulfur_ppmv": sulfur_ppmv,
                "gate_status": status,
                "reason": reason,
                "leaf_sha256": leaf_digest,
            }
        )

    merkle_bundle = build_merkle_tree(leaf_hashes)
    for idx, pkt_record in enumerate(evaluated_packets):
        pkt_record["merkle_proof"] = merkle_bundle["proofs"][idx]

    newly_synced = warehouse.sync_from_audit_vault()
    verified_count = sum(1 for p in evaluated_packets if p["gate_status"] == "VERIFIED")
    quarantined_count = batch_size - verified_count

    return {
        "batch_id": batch_id,
        "sealed_at_utc": datetime.now(timezone.utc).isoformat(),
        "fault_mode": fault_mode,
        "batch_size": batch_size,
        "verified_count": verified_count,
        "quarantined_count": quarantined_count,
        "warehouse_newly_synced_facts": newly_synced,
        "merkle_root": merkle_bundle["merkle_root"],
        "merkle_tree_depth": merkle_bundle["tree_depth"],
        "packets": evaluated_packets,
    }


def create_edge_merkle_router(
    vault: SovereignAuditVault,
    warehouse: DimensionalAssuranceWarehouse,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/edge", tags=["OT Edge Streaming & Merkle Provenance"])

    @router.post("/simulate-stream")
    def run_edge_stream_simulation(req: EdgeStreamBatchRequest) -> Dict[str, Any]:
        return simulate_ot_edge_batch(
            vault=vault,
            warehouse=warehouse,
            batch_size=req.batch_size,
            fault_mode=req.fault_mode,
            seed=req.seed,
        )

    @router.post("/verify-merkle-proof")
    def verify_packet_merkle_proof(req: MerkleVerifyRequest) -> Dict[str, Any]:
        is_valid = verify_merkle_inclusion(
            leaf_sha256=req.leaf_sha256,
            merkle_root=req.merkle_root,
            proof=req.proof,
        )
        return {
            "leaf_sha256": req.leaf_sha256,
            "merkle_root": req.merkle_root,
            "merkle_inclusion_valid": is_valid,
        }

    return router
