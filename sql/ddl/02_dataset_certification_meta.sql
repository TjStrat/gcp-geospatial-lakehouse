-- =============================================================================
-- 02_dataset_certification_meta.sql
-- Related BigQuery Metadata Table for Dataset Certification & Stewardship
--
-- Tracks ownership, certification tier (Gold / Silver / Staging), PII flags,
-- and last verification dates directly in BigQuery so BI tools, Data Catalog,
-- and AI query guardrails can inspect governance state via SQL.
-- =============================================================================

CREATE TABLE IF NOT EXISTS `wildlife-analytics-demo.governance_meta.dataset_certification_metadata` (
  DatasetId STRING NOT NULL
    OPTIONS(description = "BigQuery dataset identifier."),
  TableName STRING NOT NULL
    OPTIONS(description = "BigQuery table or view name."),
  CertificationTier STRING NOT NULL
    OPTIONS(description = "Governance certification tier: 'Gold', 'Silver', or 'Staging'."),
  DataOwner STRING NOT NULL
    OPTIONS(description = "Team or steward responsible for schema quality and access approvals."),
  ContainsPII BOOL NOT NULL
    OPTIONS(description = "True if any column carries a PII policy tag."),
  ContainsSensitiveCoords BOOL NOT NULL
    OPTIONS(description = "True if table contains exact coordinates for sensitive species."),
  ApprovedForAIQuery BOOL NOT NULL
    OPTIONS(description = "True only for certified public/masked views approved for NL-to-SQL agents."),
  LastVerifiedAt TIMESTAMP NOT NULL
    OPTIONS(description = "Most recent Dataplex DQ scan & stewardship review timestamp."),
  Notes STRING
    OPTIONS(description = "Concise grain, lineage, or usage caveats for analysts.")
)
OPTIONS (
  description = "Central BigQuery metadata registry tracking table ownership, certification tiers, PII status, and AI-query eligibility."
);

-- Seed example governance records
MERGE `wildlife-analytics-demo.governance_meta.dataset_certification_metadata` AS target
USING (
  SELECT
    'wildlife_warehouse' AS DatasetId,
    'wildlife_observations' AS TableName,
    'Silver' AS CertificationTier,
    'Geospatial Data Engineering' AS DataOwner,
    TRUE AS ContainsPII,
    TRUE AS ContainsSensitiveCoords,
    FALSE AS ApprovedForAIQuery,
    CURRENT_TIMESTAMP() AS LastVerifiedAt,
    'Contains exact X/Y and observer PII protected by policy tags; internal steward use only.' AS Notes
  UNION ALL
  SELECT
    'public_access_gold',
    'v_public_wildlife_observations',
    'Gold',
    'Geospatial Data Engineering',
    FALSE,
    FALSE,
    TRUE,
    CURRENT_TIMESTAMP(),
    'Certified public-safe view exposing physical MaskedX/MaskedY and zero PII.'
  UNION ALL
  SELECT
    'habitat_rasters',
    'gcs_habitat_rasters_object_table',
    'Gold',
    'Remote Sensing & GIS',
    FALSE,
    FALSE,
    TRUE,
    CURRENT_TIMESTAMP(),
    'BigLake Object Table cataloging unstructured habitat raster GeoTIFF layers stored in GCS.'
) AS src
ON target.DatasetId = src.DatasetId AND target.TableName = src.TableName
WHEN MATCHED THEN UPDATE SET
  CertificationTier = src.CertificationTier,
  DataOwner = src.DataOwner,
  ContainsPII = src.ContainsPII,
  ContainsSensitiveCoords = src.ContainsSensitiveCoords,
  ApprovedForAIQuery = src.ApprovedForAIQuery,
  LastVerifiedAt = src.LastVerifiedAt,
  Notes = src.Notes
WHEN NOT MATCHED THEN INSERT ROW;
