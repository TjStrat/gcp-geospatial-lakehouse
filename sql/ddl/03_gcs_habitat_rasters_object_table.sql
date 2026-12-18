-- =============================================================================
-- 03_gcs_habitat_rasters_object_table.sql
-- BigQuery BigLake Object Table for Unstructured GCS Habitat Raster Layers
--
-- Exposes unstructured GeoTIFF / Cloud-Optimized GeoTIFF (COG) habitat raster
-- layers stored in Cloud Storage directly to BigQuery via a BigLake Object Table
-- (`object_metadata = 'SIMPLE'`). Binary raster pixels remain in GCS while
-- BigQuery catalogs object URIs, file sizes, content types, and custom GCS
-- object metadata (e.g., species_name, layer_name, resolution_m) for SQL joins
-- and unified IAM governance.
-- =============================================================================

CREATE EXTERNAL TABLE IF NOT EXISTS `wildlife-analytics-demo.habitat_rasters.gcs_habitat_rasters_object_table`
WITH CONNECTION `wildlife-analytics-demo.us.biglake-gcs-connection`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://wildlife-analytics-demo-rasters/geotiff/*.tif'],
  metadata_cache_mode = 'AUTOMATIC',
  max_staleness = INTERVAL 1 HOUR,
  description = "BigLake Object Table cataloging unstructured habitat raster GeoTIFF layers stored in GCS [Grain: 1 row per GCS raster object | Use Case: Join GCS raster metadata to structured wildlife observations without duplicating binary files]."
);
