"""
Project 6 (Energy Edition): ChemData Industrial Assurance Cockpit
Author: ChemData & AI Consulting Ltd
"""

import json
import random
import sqlite3
from datetime import datetime, timezone
import pandas as pd
import plotly.express as px
import streamlit as st
from assurance_engine import SovereignAuditVault

st.set_page_config(
    page_title="ChemData Industrial Assurance Cockpit",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Enforce clean light theme with high-contrast slate typography
st.markdown(
    """
    <style>
        .stApp {
            background-color: #FFFFFF;
            color: #0F172A;
        }
        [data-testid="stSidebar"] {
            background-color: #F8FAFC;
            border-right: 1px solid #E2E8F0;
        }
        div[data-testid="stMetric"] {
            background-color: #F8FAFC;
            border: 1px solid #CBD5E1;
            padding: 14px 18px;
            border-radius: 6px;
        }
        h1, h2, h3, p, label {
            color: #0F172A !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

vault = SovereignAuditVault("sovereign_audit_vault.db")


def generate_telemetry_sample(inject_fault: bool = False) -> dict:
    assets = ["UK-H2-TEES01", "UK-H2-HUMB02", "UK-H2-GRANG03", "UK-H2-SOLENT04"]
    if not inject_fault:
        return {
            "asset_id": random.choice(assets),
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "pressure_bar": round(random.uniform(35.0, 72.0), 2),
            "temperature_c": round(random.uniform(12.0, 48.0), 2),
            "h2_purity_pct": round(random.uniform(99.65, 99.99), 3),
            "flow_rate_nm3h": round(random.uniform(8500.0, 24000.0), 1),
            "embrittlement_index": round(random.uniform(0.12, 0.45), 3),
            "operator_override": False,
        }
    fault_type = random.choice(["embrittlement", "purity", "hydraulic"])
    if fault_type == "embrittlement":
        return {
            "asset_id": "UK-H2-TEES01",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "pressure_bar": 88.5,
            "temperature_c": 68.0,
            "h2_purity_pct": 99.82,
            "flow_rate_nm3h": 19200.0,
            "embrittlement_index": 0.84,
            "operator_override": False,
        }
    if fault_type == "purity":
        return {
            "asset_id": "UK-H2-HUMB02",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "pressure_bar": 54.0,
            "temperature_c": 29.0,
            "h2_purity_pct": 98.10,  # Below ISO 14687 99.50% floor
            "flow_rate_nm3h": 14100.0,
            "embrittlement_index": 0.31,
            "operator_override": False,
        }
    return {
        "asset_id": "UK-H2-GRANG03",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pressure_bar": 94.2,
        "temperature_c": 34.0,
        "h2_purity_pct": 99.91,
        "flow_rate_nm3h": 0.0,  # Static line over-pressurization
        "embrittlement_index": 0.40,
        "operator_override": False,
    }


# Sidebar: Sovereign Control & Telemetry Simulator
st.sidebar.title("Assurance Gateway Controls")
st.sidebar.caption("Sovereign On-Premise Deployment | Zero External API")

if st.sidebar.button("Ingest Nominal Batch (10 Packets)", use_container_width=True):
    for _ in range(10):
        vault.evaluate_and_log(generate_telemetry_sample(inject_fault=False))
    st.sidebar.success("10 nominal packets verified and committed to vault.")

if st.sidebar.button("Inject Physical Fault Scenario", use_container_width=True):
    status, reason = vault.evaluate_and_log(generate_telemetry_sample(inject_fault=True))
    st.sidebar.error(f"{status}: {reason}")

st.sidebar.markdown("---")
st.sidebar.subheader("Manual Payload Inspector")
with st.sidebar.form("manual_test_form"):
    m_asset = st.text_input("Asset ID", value="UK-H2-TEES01")
    m_press = st.number_input("Pressure (bar)", min_value=0.0, max_value=150.0, value=65.0)
    m_temp = st.number_input("Temperature (C)", min_value=-50.0, max_value=150.0, value=38.0)
    m_purity = st.number_input("H2 Purity (%)", min_value=90.0, max_value=100.0, value=99.85)
    m_flow = st.number_input("Flow Rate (Nm3/h)", min_value=0.0, max_value=60000.0, value=15000.0)
    m_ei = st.slider("Embrittlement Index", min_value=0.0, max_value=1.0, value=0.35)
    submitted = st.form_submit_button("Validate at Gateway", use_container_width=True)

    if submitted:
        manual_payload = {
            "asset_id": m_asset,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "pressure_bar": m_press,
            "temperature_c": m_temp,
            "h2_purity_pct": m_purity,
            "flow_rate_nm3h": m_flow,
            "embrittlement_index": m_ei,
            "operator_override": False,
        }
        status, reason = vault.evaluate_and_log(manual_payload)
        if status == "VERIFIED":
            st.sidebar.success(f"VERIFIED: {reason}")
        else:
            st.sidebar.error(f"QUARANTINED: {reason}")

# Main Dashboard Header
st.title("ChemData Industrial Assurance Cockpit")
st.markdown(
    "**Sovereign AI Validation Gateway & Human-in-the-Loop Asset Integrity Monitor** | "
    "Aligned with UK Energy Institute Sovereign AI Governance Standards"
)

# Load Audit Ledger
with sqlite3.connect("sovereign_audit_vault.db") as conn:
    df_audit = pd.read_sql_query(
        "SELECT * FROM telemetry_audit_log ORDER BY audit_id DESC LIMIT 250", conn
    )

if df_audit.empty:
    st.info(
        "Audit vault is currently empty. Use the left sidebar to ingest a nominal telemetry batch "
        "or inject a fault scenario to test the deterministic gateway."
    )
    st.stop()

# Parse nested telemetry fields for visualization
parsed_rows = []
for _, row in df_audit.iterrows():
    data = json.loads(row["raw_json"])
    parsed_rows.append(
        {
            "audit_id": row["audit_id"],
            "ingested_at_utc": row["ingested_at_utc"],
            "asset_id": row["asset_id"],
            "gate_status": row["gate_status"],
            "pressure_bar": data.get("pressure_bar"),
            "temperature_c": data.get("temperature_c"),
            "h2_purity_pct": data.get("h2_purity_pct"),
            "embrittlement_index": data.get("embrittlement_index"),
            "payload_sha256": row["payload_sha256"][:16] + "...",
            "reason": row["reason"],
        }
    )
df_metrics = pd.DataFrame(parsed_rows)

# KPI Row
total_packets = len(df_metrics)
verified_count = int((df_metrics["gate_status"] == "VERIFIED").sum())
quarantined_count = int((df_metrics["gate_status"] == "QUARANTINED").sum())
assurance_rate = (verified_count / total_packets) * 100.0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Packets Evaluated", f"{total_packets}")
col2.metric("Verified for AI Inference", f"{verified_count}")
col3.metric("Quarantined at Gateway", f"{quarantined_count}")
col4.metric("Deterministic Integrity Rate", f"{assurance_rate:.1f}%")

st.markdown("---")

# Visual Analytics Row
chart_left, chart_right = st.columns(2)

with chart_left:
    st.subheader("Thermodynamic Operating Envelope (P vs. T)")
    fig_scatter = px.scatter(
        df_metrics,
        x="temperature_c",
        y="pressure_bar",
        color="gate_status",
        symbol="asset_id",
        color_discrete_map={"VERIFIED": "#0D9488", "QUARANTINED": "#DC2626"},
        labels={
            "temperature_c": "Line Temperature (C)",
            "pressure_bar": "Operating Pressure (bar)",
            "gate_status": "Gateway Decision",
        },
        template="plotly_white",
    )
    fig_scatter.update_layout(height=360, margin=dict(l=20, r=20, t=30, b=20))
    st.plotly_chart(fig_scatter, use_container_width=True)

with chart_right:
    st.subheader("Hydrogen Embrittlement Risk by Asset")
    fig_bar = px.box(
        df_metrics,
        x="asset_id",
        y="embrittlement_index",
        color="gate_status",
        color_discrete_map={"VERIFIED": "#0D9488", "QUARANTINED": "#DC2626"},
        labels={
            "asset_id": "UK Infrastructure Asset",
            "embrittlement_index": "Embrittlement Index (0-1)",
            "gate_status": "Gateway Decision",
        },
        template="plotly_white",
    )
    fig_bar.update_layout(height=360, margin=dict(l=20, r=20, t=30, b=20))
    st.plotly_chart(fig_bar, use_container_width=True)

# Audit Ledger Table
st.subheader("Immutable Cryptographic Audit Ledger (Latest 250 Records)")
filter_status = st.selectbox("Filter by Gateway Status", ["ALL", "VERIFIED", "QUARANTINED"])
df_display = (
    df_metrics
    if filter_status == "ALL"
    else df_metrics[df_metrics["gate_status"] == filter_status]
)

st.dataframe(
    df_display[
        [
            "audit_id",
            "ingested_at_utc",
            "asset_id",
            "gate_status",
            "pressure_bar",
            "temperature_c",
            "h2_purity_pct",
            "embrittlement_index",
            "payload_sha256",
            "reason",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)

