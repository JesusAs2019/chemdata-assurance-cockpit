"""
Phase 3 & Phase 4 Deterministic Verification Suite:
- Phase 3: Governed JSON-RPC 2.0 MCP Server (initialize, tools/list, resources/read, tools/call)
- Phase 4: OT Edge SCADA Streaming Simulation & SHA-256 Merkle-Tree Batch Provenance
"""

import json
from fastapi.testclient import TestClient
from api import app

client = TestClient(app)


def test_phase3_mcp_initialize_and_tools():
    init_res = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert init_res.status_code == 200
    assert init_res.json()["result"]["serverInfo"]["name"] == "chemdata-sovereign-energy-mcp"

    tools_res = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    )
    tool_names = [t["name"] for t in tools_res.json()["result"]["tools"]]
    assert "validate_hydrogen_telemetry" in tool_names
    assert "query_star_schema_integrity" in tool_names
    assert "verify_audit_digest" in tool_names


def test_phase3_mcp_resource_and_tool_execution():
    res = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "resources/read",
            "params": {"uri": "chemdata://standards/iso-14687-grade-d"},
        },
    )
    assert res.status_code == 200
    limits = json.loads(res.json()["result"]["contents"][0]["text"])["limits"]
    assert limits["total_sulfur_ppmv_max"] == 0.004

    call_res = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "validate_hydrogen_telemetry",
                "arguments": {
                    "asset_id": "UK-H2-TEES01",
                    "pressure_bar": 65.0,
                    "temperature_c": 38.0,
                    "h2_purity_pct": 99.98,
                    "flow_rate_nm3h": 15000.0,
                    "embrittlement_index": 0.35,
                },
            },
        },
    )
    assert call_res.status_code == 200
    tool_out = json.loads(call_res.json()["result"]["content"][0]["text"])
    assert tool_out["gate_status"] == "VERIFIED"

    verify_res = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "verify_audit_digest",
                "arguments": {"payload_sha256": tool_out["payload_sha256"]},
            },
        },
    )
    verify_out = json.loads(verify_res.json()["result"]["content"][0]["text"])
    assert verify_out["verified_in_vault"] is True


def test_phase4_edge_stream_and_merkle_proof():
    stream_res = client.post(
        "/api/v1/edge/simulate-stream",
        json={"batch_size": 6, "fault_mode": "MIXED_REALISTIC", "seed": 7},
    )
    assert stream_res.status_code == 200
    body = stream_res.json()
    assert body["batch_size"] == 6
    assert body["verified_count"] == 4
    assert body["quarantined_count"] == 2
    assert len(body["merkle_root"]) == 64

    first_pkt = body["packets"][0]
    proof_res = client.post(
        "/api/v1/edge/verify-merkle-proof",
        json={
            "leaf_sha256": first_pkt["leaf_sha256"],
            "merkle_root": body["merkle_root"],
            "proof": first_pkt["merkle_proof"],
        },
    )
    assert proof_res.status_code == 200
    assert proof_res.json()["merkle_inclusion_valid"] is True

    # Tampered leaf hash must fail Merkle verification
    tampered_hash = ("0" if first_pkt["leaf_sha256"][0] != "0" else "1") + first_pkt["leaf_sha256"][1:]
    tamper_res = client.post(
        "/api/v1/edge/verify-merkle-proof",
        json={
            "leaf_sha256": tampered_hash,
            "merkle_root": body["merkle_root"],
            "proof": first_pkt["merkle_proof"],
        },
    )
    assert tamper_res.status_code == 200
    assert tamper_res.json()["merkle_inclusion_valid"] is False
