"""
Declarative Append-Only BigQuery ETL Metadata Catalog.

Governance Rules:
1. High-signal, concise notes ONLY — `[Grain: ... | ETL: ... | Caveats: ...]`.
2. Touch ONLY tables and columns derived, masked, or enriched by ETLs.
3. Strictly APPEND-ONLY: preserves existing steward descriptions in BigQuery and
   appends ` | [ETL: ...]` so manual edits are never clobbered.
"""

STANDARD_DERIVED_COLUMNS: dict[str, tuple[str, str]] = {
    "SpeciesName": (
        "Authoritative common species name",
        "[ETL: Standardized via species lookup join; primary BigQuery cluster key]",
    ),
    "ScientificName": (
        "Binomial scientific name (Genus species)",
        "[ETL: Validated by Dataplex binomial-nomenclature scan]",
    ),
    "MaskedX": (
        "Fuzzed longitude within <=0.5 mi radius",
        "[ETL: Deterministic cos(Y)-scaled offset locked across runs | Caveat: Do not use for <1 km microhabitat modeling]",
    ),
    "MaskedY": (
        "Fuzzed latitude within <=0.5 mi radius",
        "[ETL: Deterministic radial offset locked across runs | Caveat: Do not use for <1 km microhabitat modeling]",
    ),
    "SHAPE": (
        "Exact point/feature geography",
        "[ETL: Constructed as WKT Point(X, Y) during Cloud Run Function ingestion | Governance: Policy-tag protected]",
    ),
}


ETL_TABLE_CATALOG: dict[tuple[str, str], dict] = {
    ("wildlife_warehouse", "wildlife_observations"): {
        "table_note": (
            "Curated outdoor wildlife & habitat observations",
            "[Grain: 1 row per observation event | ETL: Cloud Run Function ingest_observations | Caveats: Partitioned by YEAR(ObservationDate) and clustered by SpeciesName; use MaskedX/MaskedY for non-steward queries]",
        ),
        "std_derived": ["SpeciesName", "ScientificName", "MaskedX", "MaskedY", "SHAPE"],
        "columns": {
            "ObservationDate": (
                "Observation date (YEAR partition key)",
                "[ETL: Normalized to ISO DATE; filter on ObservationDate for partition pruning]",
            ),
        },
    },
    ("habitat_rasters", "gcs_habitat_rasters_object_table"): {
        "table_note": (
            "BigLake Object Table over unstructured habitat raster GeoTIFF layers in GCS",
            "[Grain: 1 row per GCS raster object | ETL: Cataloged via BigLake GCS connection (object_metadata = 'SIMPLE') | Caveats: Binary pixels remain in GCS; extract custom species_name/layer_name from object metadata array]",
        ),
        "std_derived": [],
        "columns": {
            "uri": (
                "Cloud Storage object URI",
                "[ETL: Managed automatically by BigLake Object Table pointing to GeoTIFF/COG asset in GCS]",
            ),
        },
    },
}


def merge_description(existing: str | None, fallback_phrase: str, etl_tag: str) -> str:
    """Append an `[ETL: ...]` note without overwriting existing BigQuery steward descriptions."""
    current = (existing or "").strip()
    if etl_tag in current:
        return current
    if not current:
        return f"{fallback_phrase} {etl_tag}".strip()
    return f"{current} | {etl_tag}"
