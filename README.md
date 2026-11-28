# ChemData Industrial Assurance Cockpit (Sovereign AI Edition)

[![Assurance Cockpit CI](https://github.com/JesusAs2019/chemdata-assurance-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/JesusAs2019/chemdata-assurance-cockpit/actions/workflows/ci.yml)

**Author:** ChemData & AI Consulting

## Executive Overview

An on-premise, zero-external-API validation gateway and human-in-the-loop control center built for UK critical energy infrastructure. Aligned with the UK Energy Institute's *Sovereign AI for UK Energy Security* recommendations, this engine enforces deterministic physical, thermodynamic, and ISO 14687 chemical boundary contracts before telemetry reaches downstream predictive AI models.

## Core Architecture

1. **Deterministic Assurance Gateway (`assurance_engine.py`)**: 

Enforces Pydantic v2 physical contracts (pressure, temperature, ISO 14687 Grade D hydrogen purity, hydraulic lock detection, and high-P/T steel embrittlement envelopes).

2. **Sovereign Cryptographic Audit Vault (`sovereign_audit_vault.db`)**: 

Persists every accepted and quarantined packet in an immutable local SQLite ledger stamped with a deterministic SHA-256 payload digest for regulatory lineage.

3. **Human-in-the-Loop Engineering Cockpit (`app.py`)**: 

High-contrast Streamlit and Plotly control room interface allowing engineers to inspect thermodynamic operating envelopes, test manual edge-case payloads, and audit quarantined anomalies in real time.

## Quickstart
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
streamlit run app.py
