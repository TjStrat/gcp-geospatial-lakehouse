# gcp-geospatial-lakehouse

> [!NOTE]
> **Portfolio Context:** This repository contains clean-room example demo scripts and SQL templates loosely mirroring patterns from my private organizational repositories (which cannot be shared publicly due to data privacy and organizational protection requirements). All schemas, datasets, and records here are **100% synthetic**—built to illustrate my production GCP data engineering architecture, coding style, governance patterns, and AI-assisted engineering workflow.

A clean-room, production-styled **GCP Geospatial Data Engineering & Governance** portfolio repository modeled around **Outdoor Wildlife, Habitat & Public-Access Telemetry**.

All schemas, datasets, and records are **100% synthetic** and locally testable via `pytest` with zero GCP credentials required, while the SQL DDL, Cloud Run Functions, and Dataplex Data Quality scan scripts reflect real-world production patterns on Google Cloud Platform.

---

## Architecture Overview

```mermaid
flowchart LR
    A["Synthetic Field Surveys &<br/>Spatial Layers (JSON / WKT)"] --> B["Cloud Run Function<br/>(functions/ingest_observations)"]
    B --> C["BigQuery Native Tables<br/>(Partitioned by YEAR,<br/>Clustered by SpeciesName)"]
    D["Unstructured Habitat<br/>Raster Layers (GCS)"] --> E["BigLake Object Table<br/>(BigQuery External)"]
    C --> F["BigQuery-Native Governance<br/>• Physical MaskedX / MaskedY<br/>• PII Policy Tags & Masking Rules<br/>• Certification Metadata Table"]
    C --> G["Dataplex Quality Scans<br/>(On-Demand, Cost-Controlled)<br/>& Metadata Catalog Sync"]
    F --> H["Certified Public Views<br/>(Downstream BI & AI Consumers)"]
    E --> H
```

---

## What This Repository Demonstrates

| Pillar | Implementation in This Repo |
| :--- | :--- |
| **Cloud Run Functions ETL** | `functions/ingest_observations/main.py` — Clean-column sanitization, `CustomJSONEncoder` for `NaN`/`NaT`/timestamps, Shapely WKT -> BigQuery `GEOGRAPHY`, deterministic radial coordinate masking (`MaskedX`/`MaskedY`), explicit schema inference, and `load_table_from_json`. |
| **BigQuery Partitioning & Clustering** | `sql/ddl/01_wildlife_observations.sql` & `sql/ddl/05_partitioning_migration.sql` — Partitioned by `DATE_TRUNC(ObservationDate, YEAR)` and clustered by `SpeciesName, SpeciesGroup, SpeciesCategory` (applied when tables exceed ~1M rows), with safeguarded `COPY` + `ASSERT` soft-delete backups before `DROP`. |
| **BigLake Object Table for Unstructured GCS Data** | `sql/ddl/03_gcs_habitat_rasters_object_table.sql` — BigQuery BigLake Object Table (`object_metadata = 'SIMPLE'`) over unstructured habitat raster GeoTIFF layers stored in GCS so spatial surveys can join against raster metadata without duplicating binary files. |
| **BigQuery-Native Governance** | `sql/ddl/02_dataset_certification_meta.sql`, `sql/governance/policy_tags_and_masking_rules.sql`, `sql/ddl/04_public_access_views.sql` — Inline table/column `OPTIONS(description=...)`, related BigQuery certification metadata table, **physical masked coordinate columns** (`MaskedX`, `MaskedY`), and BigQuery policy-tag masking rules for PII & sensitive species. |
| **Dataplex Quality Scans & Metadata Sync** | `scripts/sync_dataplex_scans.py` & `scripts/etl_metadata_catalog.py` — `--dry-run` / `--apply` on-demand Dataplex DQ scan manager (checking binomial nomenclature, clean nulls, coordinate bounds, and `MaskedX != X` / `MaskedY != Y` verification) + append-only BigQuery metadata catalog. |

---

## Quickstart (Local Verification — No GCP Account Required)

Run these commands from the repository root in **Windows PowerShell** (calling `.venv\Scripts\python.exe` directly avoids PowerShell script-execution policy errors):

```powershell
# 1. Create a virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# 2. Generate a deterministic synthetic dataset preview
.\.venv\Scripts\python.exe src\synthetic_data.py

# 3. Preview the on-demand Dataplex Quality Scan payload (dry-run)
.\.venv\Scripts\python.exe scripts\sync_dataplex_scans.py --dry-run

# 4. Run the full test suite (ETL, masking, DQ rules, SQL governance checks)
.\.venv\Scripts\python.exe -m pytest -v
```

*(On macOS/Linux, replace `.\.venv\Scripts\python.exe` with `./.venv/bin/python`.)*

---

## Project Layout

```text
gcp-geospatial-lakehouse/
├── functions/
│   └── ingest_observations/
│       ├── main.py
│       └── requirements.txt
├── scripts/
│   ├── etl_metadata_catalog.py
│   └── sync_dataplex_scans.py
├── sql/
│   ├── ddl/
│   │   ├── 01_wildlife_observations.sql
│   │   ├── 02_dataset_certification_meta.sql
│   │   ├── 03_gcs_habitat_rasters_object_table.sql
│   │   ├── 04_public_access_views.sql
│   │   └── 05_partitioning_migration.sql
│   ├── governance/
│   │   └── policy_tags_and_masking_rules.sql
│   └── quality/
│       └── dq_audit_summary.sql
├── src/
│   └── synthetic_data.py
└── tests/
    ├── test_ingest_observations.py
    ├── test_dataplex_scans.py
    └── test_sql_governance.py
```
