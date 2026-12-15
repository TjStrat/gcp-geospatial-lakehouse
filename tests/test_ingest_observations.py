from unittest.mock import MagicMock

from google.cloud import bigquery
import pandas as pd

from functions.ingest_observations.main import (
    clean_columns,
    infer_bq_schema,
    ingest_wildlife_observations,
    prepare_observation_features,
)
from src.synthetic_data import generate_synthetic_observations, mask_coordinates


def test_clean_columns_drops_esri_fields_and_sanitizes_names():
    df = pd.DataFrame([{"Species.Name": "Mule Deer", "SHAPE.STLength()": 12.3, "Count (Total)": 4}])
    cleaned = clean_columns(df)
    assert "SHAPE.STLength()" not in cleaned.columns
    assert list(cleaned.columns) == ["Species_Name", "Count__Total_"]


def test_mask_coordinates_is_deterministic_and_distinct():
    mx1, my1 = mask_coordinates("abc-123", -111.891, 40.7608)
    mx2, my2 = mask_coordinates("abc-123", -111.891, 40.7608)
    assert (mx1, my1) == (mx2, my2)
    assert mx1 != -111.891
    assert my1 != 40.7608
    # Confirm offset stays within ~0.5 miles (~0.01 deg)
    assert abs(mx1 - (-111.891)) < 0.015
    assert abs(my1 - 40.7608) < 0.015


def test_prepare_observation_features_and_schema_inference():
    raw = generate_synthetic_observations(count=5, seed=99)
    prepared = prepare_observation_features(pd.DataFrame(raw))
    assert len(prepared) == 5

    first = prepared[0]
    assert "SHAPE.STLength()" not in first
    assert first["SHAPE"].startswith("POINT (")
    assert first["MaskedSHAPE"].startswith("POINT (")
    assert first["MaskedX"] != first["X"]
    assert first["MaskedY"] != first["Y"]

    schema = infer_bq_schema(prepared)
    schema_map = {f.name: f.field_type for f in schema}
    assert schema_map["SHAPE"] == bigquery.SqlTypeNames.GEOGRAPHY
    assert schema_map["MaskedSHAPE"] == bigquery.SqlTypeNames.GEOGRAPHY
    assert schema_map["ObservationDate"] == bigquery.SqlTypeNames.DATE
    assert schema_map["IsSensitiveSpecies"] == bigquery.SqlTypeNames.BOOLEAN


def test_ingest_wildlife_observations_uploads_to_mocked_bigquery():
    mock_client = MagicMock()
    mock_job = MagicMock()
    mock_job.output_rows = 50
    mock_client.load_table_from_json.return_value = mock_job

    result = ingest_wildlife_observations(request=None, bq_client=mock_client)

    assert result == "complete"
    mock_client.load_table_from_json.assert_called_once()
    loaded_rows = mock_client.load_table_from_json.call_args[0][0]
    assert len(loaded_rows) == 50
    mock_job.result.assert_called_once()
