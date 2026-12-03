# ChemData Sovereign Hydrogen Assurance Cockpit

Deterministic, physics-constrained data engineering and AI assurance gateway for UK hydrogen transmission networks (`energy.chemdataai.com`), enforcing **ISO 14687 Grade D** multi-impurity contracts, real-gas compressibility (Z-factor) conservation laws, **Kimball Star Schema** dimensional warehousing, a governed **JSON-RPC 2.0 MCP server**, and **SHA-256 Merkle-tree** OT edge batch provenance.

**Live Production API:** `https://chemdata-assurance-cockpit.onrender.com`  
**Interactive Cockpit UI:** `https://energy.chemdataai.com`

---

## Repository Structure

```text
chemdata-assurance-cockpit/
??? api.py                             # FastAPI entry point mounting REST, Warehouse, MCP, and OT Edge routers
??? assurance_engine.py                # Deterministic ISO 14687 Grade D & real-gas Z-factor physics gate + SQLite Audit Vault
??? warehouse_analytics.py             # Kimball Star Schema ETL & analytical window engine (3 Dimensions, 1 Fact)
??? mcp_server.py                      # Phase 3: Governed JSON-RPC 2.0 Model Context Protocol (MCP) server (/mcp)
??? edge_merkle_engine.py              # Phase 4: OT SCADA edge streaming simulator & SHA-256 Merkle-tree batch provenance
??? requirements.txt                   # Production Python dependencies (FastAPI, Pydantic V2, DuckDB, pytest)
??? render.yaml                        # Render cloud deployment blueprint
??? .github/
?   ??? workflows/                     # Automated CI pipeline running deterministic pytest suite on push
??? tests/
    ??? test_api.py                    # REST endpoint & UK utility CDI/BNA arbitration tests
    ??? test_assurance_engine.py       # Physics gate, embrittlement, purity floor, and SHA-256 ledger tests
    ??? test_warehouse_sql.py          # Kimball Star Schema foreign-key & transient window query tests
    ??? test_phase1_phase2_upgrades.py # ISO 14687 multi-impurity, sulfur, CO sum, and Z-factor tests
    ??? test_phase3_and_phase4.py      # MCP JSON-RPC 2.0 protocol & Merkle inclusion proof tests
```

*(Note: Local BI artifacts such as `sovereign_audit_vault.db`, `bi_star_schema.db`, `bi_exports/*.parquet`, and `export_bi_star_schema.py` are excluded from version control via `.gitignore`.)*

---

## Core Architecture & Endpoints

### 1. Deterministic Physics & Compliance Gate (`assurance_engine.py`)
* **ISO 14687 Grade D Multi-Impurity Contract:** Enforces minimum H2 purity (>= 99.50%), total sulfur cap (<= 0.004 ppmv), combined carbon oxides (CO + HCHO + HCOOH <= 0.2 ppmv), water (<= 5.0 ppmv), oxygen (<= 5.0 ppmv), and API 5L metallurgical embrittlement thresholds.
* **Real-Gas Z-Factor & Transient Leak Detection:** Validates volumetric flow continuity using hydrogen compressibility Z(P, T) and flags transient pressure drops exceeding -2.5 bar/min.
* **Immutable Audit Vault:** Seals every evaluated telemetry packet with a canonical **SHA-256** digest in `telemetry_audit_log`.

### 2. Kimball Star Schema Warehouse (`warehouse_analytics.py`)
* Synchronizes audited packets into a star schema (`dim_energy_asset`, `dim_gateway_verdict`, `dim_date_hour`, and `fact_telemetry_assurance`) for SQL window analytics and zero-driver Parquet export to **Power BI Desktop**.

### 3. Governed JSON-RPC 2.0 MCP Server (`mcp_server.py`)
* **Endpoint:** `POST /mcp` (Protocol `2025-03-26`)
* **Authentication:** Optional header-based enterprise lockdown via `X-MCP-API-Key` (configured through the `MCP_API_KEY` environment variable).
* **Exposed Tools & Resources:**
  * `validate_hydrogen_telemetry` - Evaluates live telemetry against ISO 14687 and logs SHA-256 lineage.
  * `query_star_schema_integrity` - Syncs the audit vault and returns regional integrity summaries.
  * `verify_audit_digest` - Proves regulatory lineage for a 64-character SHA-256 payload digest.
  * `chemdata://standards/iso-14687-grade-d` & `chemdata://compliance/uk-bna-arbitration-rules` - Machine-readable compliance contracts.

### 4. OT Edge Streaming & Merkle-Tree Provenance (`edge_merkle_engine.py`)
* `POST /api/v1/edge/simulate-stream` - Simulates multi-cluster UK SCADA telemetry batches (`UK-H2-TEES01`, `UK-H2-HUMBER02`, `UK-H2-GRANG03`, `UK-H2-SOLENT04`), injects controlled fault modes, syncs the star schema, and seals a **64-character SHA-256 Batch Merkle Root**.
* `POST /api/v1/edge/verify-merkle-proof` - Deterministically verifies any single packet's Merkle inclusion branch against the sealed batch root.

---

## Local Setup & Verification

```bash
# 1. Activate virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Run the full 21-test deterministic verification suite
python -m pytest -v

# 3. Start the local FastAPI server
uvicorn api:app --reload --port 8000
```

---

**Author:** Jean Pierre Assiana - CEO & Principal Founder, **ChemData & AI Consulting Ltd** (London, United Kingdom)
