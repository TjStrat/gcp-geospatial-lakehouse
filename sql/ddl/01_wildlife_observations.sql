-- =============================================================================
-- 01_wildlife_observations.sql
-- Curated Wildlife & Habitat Observations Table (BigQuery Native)
--
-- Partitioned by YEAR(ObservationDate) and clustered by SpeciesName for >1M-row
-- analytical scale. Includes inline table/column descriptions and physical
-- masked coordinate columns (MaskedX, MaskedY) alongside policy-tag-protected
-- exact coordinates (X, Y, SHAPE) and observer PII.
-- =============================================================================

CREATE TABLE IF NOT EXISTS `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations` (
  RecordUUID STRING NOT NULL
    OPTIONS(description = "Deterministic unique record identifier from upstream survey ingestion."),
  ObservationDate DATE NOT NULL
    OPTIONS(description = "Date of field observation or telemetry sighting (YEAR partition key)."),
  SpeciesName STRING NOT NULL
    OPTIONS(description = "Authoritative common species name [ETL: Standardized via species lookup join; primary cluster key]."),
  ScientificName STRING NOT NULL
    OPTIONS(description = "Binomial scientific name (Genus species) validated by Dataplex binomial-nomenclature check."),
  SpeciesGroup STRING
    OPTIONS(description = "Broad taxonomic group (e.g., Mammals, Birds, Aquatics, Plants)."),
  SpeciesCategory STRING
    OPTIONS(description = "Mid-level management category (e.g., Big Game, Coldwater Fish, Sensitive Raptor)."),
  DetectionStatus STRING
    OPTIONS(description = "Standardized detection result: 'Presence' or 'Absence'."),
  IsSensitiveSpecies BOOL NOT NULL
    OPTIONS(description = "True when exact coordinates must remain restricted to authorized biologists."),
  PublicLandUnit STRING
    OPTIONS(description = "Public land management unit name (e.g., National Forest / BLM District)."),

  -- Exact spatial coordinates (restricted via BigQuery Policy Tags for sensitive species)
  X FLOAT64
    OPTIONS(description = "Exact WGS84 longitude [Governance: Protected by sensitive-location policy tag]."),
  Y FLOAT64
    OPTIONS(description = "Exact WGS84 latitude [Governance: Protected by sensitive-location policy tag]."),
  SHAPE GEOGRAPHY
    OPTIONS(description = "Exact point/feature geography [ETL: Constructed as WKT Point(X, Y) during Cloud Run ingestion]."),

  -- Physical masked coordinates (safe for public views & general analytics)
  MaskedX FLOAT64 NOT NULL
    OPTIONS(description = "Fuzzed WGS84 longitude within <=0.5 mi radius [ETL: Deterministic cos(Y)-scaled offset locked across runs | Caveat: Do not use for <1 km microhabitat modeling]."),
  MaskedY FLOAT64 NOT NULL
    OPTIONS(description = "Fuzzed WGS84 latitude within <=0.5 mi radius [ETL: Deterministic radial offset locked across runs | Caveat: Do not use for <1 km microhabitat modeling]."),
  MaskedSHAPE GEOGRAPHY
    OPTIONS(description = "Public-safe fuzzed point geography constructed from (MaskedX, MaskedY)."),

  -- Observer PII (governed via BigQuery Policy Tags & Data Masking Rules)
  ObserverName STRING
    OPTIONS(description = "Field biologist or citizen observer name [PII: Governed by BigQuery policy tag masking rule]."),
  ObserverEmail STRING
    OPTIONS(description = "Field observer contact email [PII: Governed by BigQuery policy tag masking rule]."),

  IngestedAt TIMESTAMP NOT NULL
    OPTIONS(description = "UTC timestamp when the Cloud Run Function loaded this record.")
)
PARTITION BY DATE_TRUNC(ObservationDate, YEAR)
CLUSTER BY SpeciesName, SpeciesGroup, SpeciesCategory
OPTIONS (
  require_partition_filter = FALSE,
  description = "Curated outdoor wildlife & habitat observations [Grain: 1 row per observation event | ETL: Cloud Run Function ingest_observations | Caveats: Filter by ObservationDate for partition pruning; use MaskedX/MaskedY for public or non-privileged analysis]."
);
