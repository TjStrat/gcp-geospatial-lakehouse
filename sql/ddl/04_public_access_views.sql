-- =============================================================================
-- 04_public_access_views.sql
-- Certified Gold Views for Public, BI, and AI-Agent Consumption
--
-- Exposes physical masked coordinates (MaskedX, MaskedY, MaskedSHAPE) and
-- excludes all observer PII and exact sensitive-species coordinates.
-- =============================================================================

CREATE OR REPLACE VIEW `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations`
OPTIONS (
  description = "Certified Gold view of wildlife observations safe for BI dashboards, public maps, and AI query agents. Uses physical MaskedX/MaskedY coordinates and excludes observer PII."
) AS
SELECT
  RecordUUID,
  ObservationDate,
  SpeciesName,
  ScientificName,
  SpeciesGroup,
  SpeciesCategory,
  DetectionStatus,
  IsSensitiveSpecies,
  PublicLandUnit,
  MaskedX,
  MaskedY,
  MaskedSHAPE,
  IngestedAt
FROM `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`;

CREATE OR REPLACE VIEW `wildlife-analytics-demo.public_access_gold.v_species_habitat_raster_summary`
OPTIONS (
  description = "Certified Gold view joining public wildlife observation counts with GCS BigLake Object Table habitat raster metadata by SpeciesName."
) AS
WITH raster_catalog AS (
  SELECT
    uri AS GcsUri,
    size AS FileSizeBytes,
    (SELECT value FROM UNNEST(metadata) WHERE name = 'species_name') AS SpeciesName,
    (SELECT value FROM UNNEST(metadata) WHERE name = 'layer_name') AS LayerName
  FROM `wildlife-analytics-demo.habitat_rasters.gcs_habitat_rasters_object_table`
)
SELECT
  obs.SpeciesName,
  obs.ScientificName,
  obs.SpeciesGroup,
  obs.PublicLandUnit,
  EXTRACT(YEAR FROM obs.ObservationDate) AS ObservationYear,
  COUNT(*) AS ObservationCount,
  COUNT(DISTINCT ras.GcsUri) AS AvailableHabitatRasters,
  ARRAY_AGG(DISTINCT ras.LayerName IGNORE NULLS LIMIT 10) AS HabitatRasterLayers
FROM `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations` AS obs
LEFT JOIN raster_catalog AS ras
  ON obs.SpeciesName = ras.SpeciesName
GROUP BY
  obs.SpeciesName,
  obs.ScientificName,
  obs.SpeciesGroup,
  obs.PublicLandUnit,
  ObservationYear;
