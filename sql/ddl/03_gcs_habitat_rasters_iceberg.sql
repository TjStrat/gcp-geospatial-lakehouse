-- =============================================================================
-- 03_gcs_habitat_rasters_iceberg.sql
-- BigQuery Apache Iceberg (BigLake) Table for Unstructured GCS Raster Layers
--
-- Used specifically for unstructured raster/imagery assets stored in Cloud Storage
-- (GeoTIFF habitat suitability layers, canopy cover, stream temperature rasters)
-- so BigQuery SQL can catalog, govern, and join raster metadata with structured
-- wildlife observations without duplicating large binary files.
-- =============================================================================

CREATE TABLE IF NOT EXISTS `wildlife-analytics-demo.habitat_rasters.gcs_habitat_rasters_iceberg` (
  RasterId STRING NOT NULL
    OPTIONS(description = "Unique identifier for the habitat raster tile."),
  LayerName STRING NOT NULL
    OPTIONS(description = "Logical habitat layer name (e.g., 'mule_deer_winter_range_suitability')."),
  SpeciesName STRING
    OPTIONS(description = "Target species associated with this suitability raster, if species-specific."),
  AcquisitionYear INT64 NOT NULL
    OPTIONS(description = "Year the underlying remote-sensing or habitat model raster was produced."),
  ResolutionMeters FLOAT64 NOT NULL
    OPTIONS(description = "Spatial pixel resolution in meters (e.g., 10.0, 30.0)."),
  CRS STRING NOT NULL
    OPTIONS(description = "Coordinate Reference System EPSG code (e.g., 'EPSG:5070' or 'EPSG:4326')."),
  BoundingBoxWKT STRING NOT NULL
    OPTIONS(description = "WKT POLYGON footprint of the raster tile for spatial intersection queries."),
  GcsUri STRING NOT NULL
    OPTIONS(description = "Cloud Storage URI pointing to the unstructured GeoTIFF / COG object."),
  FileSizeBytes INT64
    OPTIONS(description = "Binary object size in GCS for storage cost tracking."),
  UpdatedAt TIMESTAMP NOT NULL
    OPTIONS(description = "UTC timestamp of last raster catalog refresh.")
)
CLUSTER BY SpeciesName, LayerName
WITH CONNECTION `wildlife-analytics-demo.us.biglake-gcs-connection`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://wildlife-analytics-demo-rasters/iceberg/habitat_rasters/',
  description = "BigLake Apache Iceberg table cataloging unstructured habitat raster layers stored in GCS [Grain: 1 row per GeoTIFF/COG raster tile | Use Case: Join spatial footprints to wildlife_observations]."
);
