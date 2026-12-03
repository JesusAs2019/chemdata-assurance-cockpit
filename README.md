# ChemData Industrial Assurance & Dimensional Warehouse (Sovereign AI Edition)

[![Assurance Cockpit CI](https://github.com/JesusAs2019/chemdata-assurance-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/JesusAs2019/chemdata-assurance-cockpit/actions/workflows/ci.yml)
[![Live Swagger API](https://img.shields.io/badge/Live_API-Swagger_UI-0D9488?style=flat&logo=fastapi)](https://chemdata-assurance-cockpit.onrender.com/docs)
[![Kimball Star Schema](https://img.shields.io/badge/Data_Warehouse-Kimball_Star_Schema-0F172A?style=flat&logo=postgresql)](https://chemdata-assurance-cockpit.onrender.com/api/v1/warehouse/analytics)
[![Interactive Cockpit](https://img.shields.io/badge/Frontend-energy.chemdataai.com-0284C7?style=flat)](https://energy.chemdataai.com)

**Author:** Jean Pierre Assiana - CEO & Principal Founder, **ChemData & AI Consulting Ltd** (London, United Kingdom)

## Executive Overview

An end-to-end, sovereign energy data engineering and AI assurance platform built for UK critical hydrogen infrastructure and regulated utilities (`energy.chemdataai.com`). Aligned with the UK Energy Institute's *Sovereign AI for UK Energy Security* recommendations, this repository combines deterministic **ISO 14687 Grade D** & real-gas **$Z$-factor** telemetry validation, cryptographic **SHA-256** audit logging, a **Kimball Star Schema** data warehouse, a governed **JSON-RPC 2.0 MCP server**, and **SHA-256 Merkle-tree** OT edge batch provenance.

* **Interactive Cockpit UI:** [https://energy.chemdataai.com](https://energy.chemdataai.com)
* **Live API & Swagger Documentation:** [https://chemdata-assurance-cockpit.onrender.com/docs](https://chemdata-assurance-cockpit.onrender.com/docs)
* **Live Star Schema Analytics Endpoint:** [https://chemdata-assurance-cockpit.onrender.com/api/v1/warehouse/analytics](https://chemdata-assurance-cockpit.onrender.com/api/v1/warehouse/analytics)

---

## End-to-End Architecture

1. **Deterministic Physics & Compliance Gateway (`assurance_engine.py`)**
   - Enforces Pydantic v2 physical and chemical boundary contracts before telemetry reaches downstream predictive AI models: **ISO 14687 Grade D** multi-impurity thresholds (minimum H2 purity >= 99.50%, total sulfur <= 0.004 ppmv, combined carbon oxides CO + HCHO + HCOOH <= 0.2 ppmv, water <= 5.0 ppmv, oxygen <= 5.0 ppmv), real-gas compressibility ($Z(P, T)$) volumetric flow conservation, transient leak detection (> -2.5 bar/min), static hydraulic lock detection, and API 5L high-P/T steel embrittlement limits.

2. **Sovereign Cryptographic Audit Vault (`sovereign_audit_vault.db`)**
   - Persists every accepted (`VERIFIED`) and rejected (`QUARANTINED`) packet in an immutable SQLite ledger (`telemetry_audit_log`) stamped with a deterministic **SHA-256** payload digest for full regulatory lineage.

3. **Kimball Star Schema Data Warehouse & SQL Window Analytics (`sql/star_schema_warehouse.sql` & `warehouse_analytics.py`)**
   - Transforms flat cryptographic audit logs via incremental, idempotent ETL into an enterprise dimensional warehouse consisting of one central fact table and three conformed dimensions (plus zero-driver Parquet export for **Power BI Desktop**):
     - **`fact_telemetry_assurance`**: Grain of one evaluated sensor packet, storing numerical telemetry (`pressure_bar`, `temperature_c`, `h2_purity_pct`, `flow_rate_nm3h`, `embrittlement_index`) and SHA-256 lineage keys.
     - **`dim_energy_asset`**: Slowly Changing Dimension (SCD Type 2) tracking UK hydrogen clusters (`UK-H2-TEES01`, `UK-H2-HUMBER02`, `UK-H2-GRANG03`, `UK-H2-SOLENT04`), pipeline metallurgy grades (`API 5L X52/X60/X65`), and maximum design pressures.
     - **`dim_gateway_verdict`**: Conformed rule classification dimension mapping deterministic verdicts to regulatory standards (`ISO 14687`, `ASME B31.12`, `IGEM/TD/1`).
     - **`dim_date_hour`**: Temporal grain dimension supporting shift-window (`DAY_SHIFT` / `NIGHT_SHIFT`) and quarterly slicing without runtime timestamp parsing.
   - Executes multi-table BI aggregations (`vw_regional_asset_integrity`) and SQL window functions (`LAG()` inter-packet pressure spike detection and `RANK()` asset embrittlement risk ranking).

4. **Production FastAPI Microservice (`api.py`)**
   - Exposes REST endpoints with OpenAPI/Swagger documentation ([/docs](https://chemdata-assurance-cockpit.onrender.com/docs)) for real-time telemetry validation (`/api/v1/assurance/evaluate`), audit ledger inspection (`/api/v1/assurance/ledger`), Kimball Star Schema BI analytics (`/api/v1/warehouse/analytics`), and UK MPAN/PSR/GDPR BNA customer arbitration (`/api/v1/cdi/arbitrate`).

5. **Governed JSON-RPC 2.0 MCP Server (`mcp_server.py`) - Phase 3**
   - Exposes Model Context Protocol (`2025-03-26`) endpoint `POST /mcp` with optional header-based enterprise lockdown (`X-MCP-API-Key` via `MCP_API_KEY`).
   - Provides governed agent tools (`validate_hydrogen_telemetry`, `query_star_schema_integrity`, `verify_audit_digest`) and machine-readable compliance resources (`chemdata://standards/iso-14687-grade-d`, `chemdata://compliance/uk-bna-arbitration-rules`).

6. **OT Edge SCADA Streaming & Merkle-Tree Provenance (`edge_merkle_engine.py`) - Phase 4**
   - Simulates multi-cluster UK SCADA telemetry batches with controlled fault injection (`POST /api/v1/edge/simulate-stream`), syncs the star schema, seals a **64-character SHA-256 Batch Merkle Root**, and verifies individual packet inclusion branches (`POST /api/v1/edge/verify-merkle-proof`).

7. **Human-in-the-Loop Engineering Cockpit (`app.py`)**
   - High-contrast Streamlit and Plotly control room interface allowing engineers to inspect thermodynamic operating envelopes, test edge-case sensor payloads, and audit quarantined anomalies in real time.

---

## Kimball Dimensional Star Schema (ERD)

```mermaid
erDiagram
    fact_telemetry_assurance ||--o{ dim_energy_asset : "asset_key (FK)"
    fact_telemetry_assurance ||--o{ dim_gateway_verdict : "status_key (FK)"
    fact_telemetry_assurance ||--o{ dim_date_hour : "date_key (FK)"

    fact_telemetry_assurance {
        bigint fact_id PK
        int source_audit_id UK
        int asset_key FK
        int status_key FK
        int date_key FK
        numeric pressure_bar
        numeric temperature_c
        numeric h2_purity_pct
        numeric flow_rate_nm3h
        numeric embrittlement_index
        char payload_sha256
        timestamptz evaluated_at_utc
    }

    dim_energy_asset {
        int asset_key PK
        varchar asset_id
        varchar site_region
        varchar pipeline_grade
        numeric max_design_pressure_bar
        timestamptz effective_from_utc
        timestamptz effective_to_utc
        boolean is_current
    }

    dim_gateway_verdict {
        int status_key PK
        varchar gate_status
        varchar rule_code UK
        varchar severity_level
        varchar regulatory_standard
    }

    dim_date_hour {
        int date_key PK
        date full_date
        smallint hour_of_day
        varchar shift_window
        varchar calendar_quarter
    }
```

---

## Repository Structure

```text
chemdata-assurance-cockpit/
|-- .github/workflows/ci.yml           # Automated GitHub Actions CI (21 pytest assertions)
|-- sql/
|   +-- star_schema_warehouse.sql      # Production PostgreSQL Kimball Star Schema DDL & BI View
|-- tests/
|   |-- test_api.py                    # FastAPI endpoint & UK utility CDI/BNA arbitration tests
|   |-- test_assurance_engine.py       # Physical, thermodynamic & SHA-256 vault tests
|   |-- test_warehouse_sql.py          # Star Schema ETL, foreign-key & SQL window tests
|   |-- test_phase1_phase2_upgrades.py # ISO 14687 multi-impurity, sulfur, CO sum & Z-factor tests
|   +-- test_phase3_and_phase4.py      # MCP JSON-RPC 2.0 protocol & Merkle inclusion proof tests
|-- api.py                             # FastAPI microservice mounting REST, Warehouse, MCP & Edge routers
|-- app.py                             # Streamlit human-in-the-loop engineering cockpit
|-- assurance_engine.py                # Pydantic v2 & ISO 14687 validation gateway + SQLite audit vault
|-- warehouse_analytics.py             # Incremental Star Schema ETL & window-function SQL engine
|-- mcp_server.py                      # Phase 3: Governed JSON-RPC 2.0 MCP server (/mcp)
|-- edge_merkle_engine.py              # Phase 4: OT SCADA edge streaming & SHA-256 Merkle provenance
|-- render.yaml                        # Render cloud deployment blueprint
+-- requirements.txt                   # Python 3.12 runtime & testing dependencies
```

---

## Local Setup & Verification

```bash
# 1. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run all 21 unit, API, SQL warehouse, MCP, and Merkle verification tests
python -m pytest -v

# 4. Launch the FastAPI microservice (Swagger UI at http://127.0.0.1:8000/docs)
uvicorn api:app --reload --port 8000

# 5. Launch the Streamlit Human-in-the-Loop Cockpit (http://localhost:8501)
streamlit run app.py
```
