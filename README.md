# ChemData Industrial Assurance & Dimensional Warehouse (Sovereign AI Edition)

[![Assurance Cockpit CI](https://github.com/JesusAs2019/chemdata-assurance-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/JesusAs2019/chemdata-assurance-cockpit/actions/workflows/ci.yml)
[![Live Swagger API](https://img.shields.io/badge/Live_API-Swagger_UI-0D9488?style=flat&logo=fastapi)](https://chemdata-assurance-cockpit.onrender.com/docs)
[![Kimball Star Schema](https://img.shields.io/badge/Data_Warehouse-Kimball_Star_Schema-0F172A?style=flat&logo=postgresql)](https://chemdata-assurance-cockpit.onrender.com/api/v1/warehouse/analytics)
[![Live Swagger API](https://img.shields.io/badge/Live_API-Swagger_UI-0D9488?style=flat&logo=fastapi)](https://chemdata-assurance-cockpit.onrender.com/docs)
[![Kimball Star Schema](https://img.shields.io/badge/Data_Warehouse-Kimball_Star_Schema-0F172A?style=flat&logo=postgresql)](https://chemdata-assurance-cockpit.onrender.com/api/v1/warehouse/analytics)

**Author:** ChemData & AI Consulting

## Executive Overview

An end-to-end, sovereign energy data engineering platform built for UK critical hydrogen infrastructure and regulated utilities. Aligned with the UK Energy Institute's *Sovereign AI for UK Energy Security* recommendations, this repository combines deterministic edge telemetry validation, cryptographic SHA-256 audit logging, a production FastAPI microservice, and a Kimball dimensional data warehouse for enterprise SQL analytics.

## End-to-End Architecture

1. **Deterministic Assurance Gateway (`assurance_engine.py`)**

   - Enforces Pydantic v2 physical and chemical boundary contracts (operating pressure, line temperature, ISO 14687 Grade D hydrogen purity floor at 99.50%, static hydraulic lock detection, and high-P/T steel embrittlement thresholds) before telemetry reaches downstream predictive AI models.

2. **Sovereign Cryptographic Audit Vault (`sovereign_audit_vault.db`)**

   - Persists every accepted (`VERIFIED`) and rejected (`QUARANTINED`) packet in an immutable local SQLite ledger stamped with a deterministic SHA-256 payload digest for full regulatory lineage.

3. **Kimball Star Schema Data Warehouse & SQL Window Analytics (`sql/star_schema_warehouse.sql` & `warehouse_analytics.py`)**
   - Transforms flat cryptographic audit logs via incremental, idempotent ETL into an enterprise dimensional warehouse consisting of one central fact table and three conformed dimensions:

     - **`fact_telemetry_assurance`**:

      Grain of one evaluated sensor packet, storing numerical telemetry (`pressure_bar`, `temperature_c`, `h2_purity_pct`, `flow_rate_nm3h`, `embrittlement_index`) and SHA-256 lineage keys.

     - **`dim_energy_asset`**:

      Slowly Changing Dimension (SCD Type 2) tracking UK hydrogen clusters (`UK-H2-TEES01`, `UK-H2-HUMB02`, `UK-H2-GRANG03`, `UK-H2-SOLENT04`), pipeline metallurgy grades (`API 5L X52/X60/X65`), and maximum design pressures.

     - **`dim_gateway_verdict`**:

      Conformed rule classification dimension mapping deterministic verdicts to regulatory standards (`ISO 14687`, `ASME B31.12`, `IGEM/TD/1`).

     - **`dim_date_hour`**:

      Temporal grain dimension supporting shift-window (`DAY_SHIFT` / `NIGHT_SHIFT`) and quarterly slicing without runtime timestamp parsing.
   - Executes multi-table BI aggregations (`vw_regional_asset_integrity`) and SQL window functions (`LAG()` inter-packet pressure spike detection and `RANK()` asset embrittlement risk ranking).

4. **Production FastAPI Microservice (`api.py`)**

   - Exposes REST endpoints with OpenAPI/Swagger documentation (`/docs`) for real-time telemetry validation (`/api/v1/assurance/evaluate`), audit ledger inspection (`/api/v1/assurance/ledger`), Kimball Star Schema BI analytics (`/api/v1/warehouse/analytics`), and UK MPAN/PSR/GDPR BNA customer arbitration (`/api/v1/cdi/arbitrate`).
   - Live API Deployment: (https://chemdata-assurance-cockpit.onrender.com/docs)

5. **Human-in-the-Loop Engineering Cockpit (`app.py`)**

   - High-contrast Streamlit and Plotly control room interface allowing engineers to inspect thermodynamic operating envelopes, test edge-case sensor payloads, and audit quarantined anomalies in real time.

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
# **Repository Structure** 
```   
    chemdata-assurance-cockpit/
â”œâ”€â”€ .github/workflows/ci.yml       # Automated GitHub Actions CI (11 pytest assertions)
â”œâ”€â”€ sql/
â”‚   â””â”€â”€ star_schema_warehouse.sql  # Production PostgreSQL Kimball Star Schema DDL & BI View
â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ test_assurance_engine.py   # Physical, thermodynamic & SHA-256 vault tests
â”‚   â”œâ”€â”€ test_api.py                # FastAPI endpoint & arbitration contract tests
â”‚   â””â”€â”€ test_warehouse_sql.py      # Star Schema ETL, foreign-key & SQL window tests
â”œâ”€â”€ api.py                         # FastAPI microservice & CORS-enabled REST gateway
â”œâ”€â”€ app.py                         # Streamlit human-in-the-loop engineering cockpit
â”œâ”€â”€ assurance_engine.py            # Pydantic v2 validation gateway & SQLite audit vault
â”œâ”€â”€ warehouse_analytics.py         # Incremental Star Schema ETL & window-function SQL engine
â””â”€â”€ requirements.txt               # Python 3.12 runtime & testing dependencies
```

# Create and activate virtual environment
```
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\Activate.ps1
```
# Dependency Installation
```
pip install -r requirements.txt
```
# Run all 11 unit, API, and SQL warehouse verification tests
```
pytest -v
```
# Launch the FastAPI microservice (Swagger UI at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs))
```
uvicorn api:app --reload --port 8000
```
# Launch the Streamlit Human-in-the-Loop Cockpit (http://localhost:8501)
```
streamlit run app.py
```


