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
  description = "Certified Gold view joining public wildlife observation counts with GCS BigLake/Iceberg habitat raster metadata by SpeciesName."
) AS
SELECT
  obs.SpeciesName,
  obs.ScientificName,
  obs.SpeciesGroup,
  obs.PublicLandUnit,
  EXTRACT(YEAR FROM obs.ObservationDate) AS ObservationYear,
  COUNT(*) AS ObservationCount,
  COUNT(DISTINCT ras.RasterId) AS AvailableHabitatRasters,
  ARRAY_AGG(DISTINCT ras.LayerName IGNORE NULLS LIMIT 10) AS HabitatRasterLayers
FROM `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations` AS obs
LEFT JOIN `wildlife-analytics-demo.habitat_rasters.gcs_habitat_rasters_iceberg` AS ras
  ON obs.SpeciesName = ras.SpeciesName
GROUP BY
  obs.SpeciesName,
  obs.ScientificName,
  obs.SpeciesGroup,
  obs.PublicLandUnit,
  ObservationYear;
