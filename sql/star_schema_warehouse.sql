-- ============================================================================
-- ChemData Industrial Assurance Warehouse: Kimball Star Schema DDL (PostgreSQL)
-- Module: chemdata-assurance-cockpit
-- Author: ChemData & AI Consulting
-- ============================================================================

-- 1. Dimension: UK Critical Energy Infrastructure Assets (SCD Type 2)
CREATE TABLE IF NOT EXISTS dim_energy_asset (
    asset_key               SERIAL PRIMARY KEY,
    asset_id                VARCHAR(32) NOT NULL,
    site_region             VARCHAR(64) NOT NULL,
    pipeline_grade          VARCHAR(32) NOT NULL,
    max_design_pressure_bar NUMERIC(6,2) NOT NULL,
    effective_from_utc      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    effective_to_utc        TIMESTAMPTZ NULL,
    is_current              BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS idx_dim_asset_lookup
    ON dim_energy_asset (asset_id, is_current);

-- 2. Dimension: Deterministic Gateway Verdict & Rule Classification
CREATE TABLE IF NOT EXISTS dim_gateway_verdict (
    status_key              SERIAL PRIMARY KEY,
    gate_status             VARCHAR(16) NOT NULL CHECK (gate_status IN ('VERIFIED', 'QUARANTINED')),
    rule_code               VARCHAR(64) NOT NULL UNIQUE,
    severity_level          VARCHAR(16) NOT NULL CHECK (severity_level IN ('NOMINAL', 'WARNING', 'CRITICAL')),
    regulatory_standard     VARCHAR(64) NOT NULL
);

-- 3. Dimension: Temporal Grain (Date & Shift Window)
CREATE TABLE IF NOT EXISTS dim_date_hour (
    date_key                INTEGER PRIMARY KEY, -- YYYYMMDDHH format
    full_date               DATE NOT NULL,
    hour_of_day             SMALLINT NOT NULL CHECK (hour_of_day BETWEEN 0 AND 23),
    shift_window            VARCHAR(16) NOT NULL,
    calendar_quarter        VARCHAR(8) NOT NULL
);

-- 4. Fact Table: Telemetry Assurance Evaluations (Grain: 1 Packet Evaluation)
CREATE TABLE IF NOT EXISTS fact_telemetry_assurance (
    fact_id                 BIGSERIAL PRIMARY KEY,
    source_audit_id         INTEGER NOT NULL UNIQUE,
    asset_key               INTEGER NOT NULL REFERENCES dim_energy_asset(asset_key),
    status_key              INTEGER NOT NULL REFERENCES dim_gateway_verdict(status_key),
    date_key                INTEGER NOT NULL REFERENCES dim_date_hour(date_key),
    pressure_bar            NUMERIC(7,2) NOT NULL,
    temperature_c           NUMERIC(6,2) NOT NULL,
    h2_purity_pct           NUMERIC(6,3) NOT NULL,
    flow_rate_nm3h          NUMERIC(10,2) NOT NULL,
    embrittlement_index     NUMERIC(5,4) NOT NULL,
    payload_sha256          CHAR(64) NOT NULL,
    evaluated_at_utc        TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fact_asset_date
    ON fact_telemetry_assurance (asset_key, date_key);

CREATE INDEX IF NOT EXISTS idx_fact_status_eval
    ON fact_telemetry_assurance (status_key, evaluated_at_utc DESC);

-- 5. Enterprise Analytical View: Regional Integrity & Embrittlement KPIs
CREATE OR REPLACE VIEW vw_regional_asset_integrity AS
SELECT
    a.site_region,
    a.asset_id,
    a.pipeline_grade,
    v.gate_status,
    v.rule_code,
    COUNT(f.fact_id) AS total_packets,
    ROUND(AVG(f.pressure_bar), 2) AS avg_pressure_bar,
    ROUND(AVG(f.h2_purity_pct), 3) AS avg_h2_purity_pct,
    ROUND(MAX(f.embrittlement_index), 4) AS peak_embrittlement_index
FROM fact_telemetry_assurance f
JOIN dim_energy_asset a ON f.asset_key = a.asset_key AND a.is_current = TRUE
JOIN dim_gateway_verdict v ON f.status_key = v.status_key
GROUP BY a.site_region, a.asset_id, a.pipeline_grade, v.gate_status, v.rule_code;
