# Data Governance Strategy & Architecture Decision Log

This living document records the core architectural, governance, and cost-management decisions for the **Outdoor Wildlife, Habitat & Public-Access Telemetry** warehouse on GCP. Decisions are updated continuously as schemas evolve and as AI-assisted engineering reviews surface new tradeoffs.

---

## 1. Governance Strategy Overview

- **Metadata Lives Where Analysts Work**: Table and column descriptions are stored directly in BigQuery (`OPTIONS(description=...)`) and enriched via an append-only metadata catalog script (`scripts/etl_metadata_catalog.py`), ensuring Data Catalog / Knowledge Catalog and downstream AI query tools always read authoritative definitions.
- **Certification Tiers in BigQuery**: Dataset ownership, stewardship status, and certification tiers (`Gold`, `Silver`, `Staging`) are tracked in a dedicated BigQuery metadata table (`governance_meta.dataset_certification_metadata`) rather than disconnected spreadsheets.
- **Spatial & PII Protection**: Sensitive-species coordinates are protected via **physical masked columns** (`MaskedX`, `MaskedY`) computed deterministically at ingestion (`<= 0.5 mi` radial offset, locked across runs so coordinates never drift), while exact coordinates (`X`, `Y`, `SHAPE`) and observer PII (`ObserverName`, `ObserverEmail`) are governed by BigQuery Policy Tags and Data Masking Rules.

---

## 2. Architecture Decision Log

### Decision 01 — Native BigQuery Partitioning & Clustering Threshold (>1M Rows)
- **Context**: Analytical tables range from small lookup tables (<10k rows) to multi-year occurrence and telemetry rollups (>1M–90M rows).
- **Decision**: Apply `PARTITION BY DATE_TRUNC(ObservationDate, YEAR)` and `CLUSTER BY SpeciesName, SpeciesGroup, SpeciesCategory` with `require_partition_filter = FALSE` on large analytical tables (>1M rows). Leave small reference tables unpartitioned to avoid partition overhead.
- **Rationale**: Biologists and analysts overwhelmingly filter by `SpeciesName` and broad time windows. Clustering on `SpeciesName` yields immediate scan-cost reductions without breaking ad-hoc queries that omit a date filter (`require_partition_filter = FALSE`).
- **Migration Safeguard**: Because BigQuery requires `DROP` + `CREATE` to alter partitioning specs, all migrations first `COPY` to `soft_deletes` and execute an `ASSERT COUNT(*) > 0` check before dropping the target table.

### Decision 02 — BigLake / Apache Iceberg Reserved for Unstructured GCS Raster Layers
- **Context**: Structured tabular observations perform best in native BigQuery storage, whereas habitat suitability rasters, aerial imagery tiles, and drone orthomosaics live as unstructured binary objects in GCS.
- **Decision**: Use **BigQuery Apache Iceberg / BigLake tables** specifically to catalog and govern unstructured raster layers in GCS (`habitat_rasters.gcs_habitat_rasters_iceberg`), while keeping structured survey observations in native BigQuery tables.
- **Rationale**: Avoids unnecessary storage duplication for multi-gigabyte raster tiles while enabling SQL joins between wildlife observations and raster metadata (extent, resolution, acquisition date, GCS URI) under unified BigQuery IAM governance.

### Decision 03 — Physical Masked Coordinate Columns + Policy Tag Masking Rules
- **Context**: Threatened, endangered, and sensitive species require spatial obfuscation for public-facing views and general analysts, while authorized biologists still need exact coordinates.
- **Decision**: Materialize `MaskedX` and `MaskedY` as **physical columns** during ETL using a deterministic hash-seeded `cos(Y)`-scaled `<= 0.5 mi` radial offset, and protect exact `X`, `Y`, `SHAPE`, and observer PII columns with BigQuery Policy Tags + Data Masking Rules.
- **Rationale**: Physical masked columns guarantee fast, consistent spatial queries across BI tools and public views without recomputing random jitter on every query (which would allow triangulation across repeated runs).

### Decision 04 — On-Demand Dataplex Data Quality Scans (Cost Control)
- **Context**: Continuous scheduled Dataplex scans across dozens of tables can create unpredictable compute spend when upstream field surveys only refresh periodically.
- **Decision**: Manage Dataplex quality scans via declarative `--dry-run` / `--apply` scripts (`scripts/sync_dataplex_scans.py`) with `trigger: {"onDemand": {}}`, exporting results to a centralized BigQuery DQ audit table (`governance_meta.dq_scan_results`) and publishing findings to Knowledge Catalog.
- **Rationale**: Keeps DQ scan costs strictly predictable while enforcing core standards: binomial scientific naming, non-null & clean-null string checks (`NA`, `n/a`, `null`), numeric coordinate bounds, and `MaskedX != X` / `MaskedY != Y` masking verification.

### Decision 05 — Cloud Run Functions for Raw-to-Staging Ingestion, BigQuery SQL for Complex Transforms
- **Context**: Geospatial APIs and field-collection endpoints require Python libraries (`shapely`, `pandas`, `google-cloud-bigquery`) for WKT conversion and JSON sanitization, whereas relational joins and taxonomy standardization scale better in SQL.
- **Decision**: Keep Cloud Run Functions focused on clean, idempotent extraction, column sanitization, WKT geometry conversion, and BigQuery JSON loading (`WRITE_TRUNCATE` to staging/curated targets); perform heavy multi-table enrichment and rollups inside BigQuery SQL.
- **AI-Assisted Resolution Note**: Reviewed schema-inference edge cases (mixed `NaN`/`NaT` timestamps and Esri system field naming) during AI-assisted design review and standardized `CustomJSONEncoder` + `clean_columns()` across all ingestion functions.
