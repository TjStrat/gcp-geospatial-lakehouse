"""
Cloud Run Function: Ingest Outdoor Wildlife & Habitat Observations into BigQuery.

Mirrors production GCP geospatial ETL patterns:
- Sanitizes invalid column names (dots, parentheses, Esri system fields)
- Serializes NaN/NaT/date/timestamp values safely via CustomJSONEncoder
- Converts spatial point geometries into WKT for BigQuery GEOGRAPHY
- Materializes deterministic physical masked coordinates (MaskedX, MaskedY, MaskedSHAPE)
- Infers explicit BigQuery SchemaFields and loads via load_table_from_json
"""

from datetime import date, datetime, time, timezone
import json
import os
import re
from typing import Any

try:
    import functions_framework
except ImportError:  # pragma: no cover - optional for local unit tests without functions-framework
    class _FallbackFunctionsFramework:
        @staticmethod
        def http(fn):
            return fn

    functions_framework = _FallbackFunctionsFramework()
from google.cloud import bigquery
import pandas as pd
from shapely.geometry import Point
from shapely.wkt import dumps as wkt_dumps

from src.synthetic_data import generate_synthetic_observations, mask_coordinates


class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if pd.isna(obj):
            return None  # Explicitly handle NaN / NaT
        elif isinstance(obj, (date, time, pd.Timestamp)):
            return obj.isoformat()
        return super().default(obj)


def extract_coordinates_points(shape: Any) -> tuple[float | None, float | None]:
    if shape is None:
        return None, None
    elif isinstance(shape, dict) and "x" in shape and "y" in shape:
        return float(shape["x"]), float(shape["y"])
    else:
        return None, None


def clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    # --- Clean Column Names --- #
    # 1. Drop common GIS/Esri system fields that BigQuery won't accept or need
    bad_fields = ["SHAPE.STLength()", "SHAPE.STArea()"]
    df = df.drop(columns=[c for c in bad_fields if c in df.columns])
    # 2. Replace any remaining invalid characters (dots, parentheses, spaces) with underscores
    # BigQuery column names allow [a-zA-Z0-9_]
    df.columns = [re.sub(r"[^a-zA-Z0-9_]", "_", c) for c in df.columns]
    return df


def prepare_observation_features(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Transform a raw observation DataFrame into BigQuery-ready JSON records with physical masks."""
    df = clean_columns(df.copy())
    features: list[dict[str, Any]] = []
    ingested_at = datetime.now(timezone.utc).isoformat()

    for index, row in df.iterrows():
        row_dict: dict[str, Any] = {}
        for col, value in row.items():
            if isinstance(value, dict):
                row_dict[col] = value
            else:
                row_dict[col] = None if pd.isna(value) else value

        x_coord, y_coord = extract_coordinates_points(row_dict.get("SHAPE"))
        if x_coord is not None and y_coord is not None:
            row_dict["X"] = x_coord
            row_dict["Y"] = y_coord
            row_dict["SHAPE"] = wkt_dumps(Point(x_coord, y_coord))

            masked_x, masked_y = mask_coordinates(str(row_dict["RecordUUID"]), x_coord, y_coord)
            row_dict["MaskedX"] = masked_x
            row_dict["MaskedY"] = masked_y
            row_dict["MaskedSHAPE"] = wkt_dumps(Point(masked_x, masked_y))
        else:
            print(f"Warning: SHAPE is None or invalid for row {index}. Setting spatial fields to None.")
            row_dict["X"] = None
            row_dict["Y"] = None
            row_dict["SHAPE"] = None
            row_dict["MaskedX"] = None
            row_dict["MaskedY"] = None
            row_dict["MaskedSHAPE"] = None

        row_dict["IngestedAt"] = ingested_at
        json_string = json.dumps(row_dict, cls=CustomJSONEncoder)
        features.append(json.loads(json_string))

    return features


def infer_bq_schema(records: list[dict[str, Any]]) -> list[bigquery.SchemaField]:
    """Infer explicit BigQuery SchemaFields from the first prepared record."""
    schema: list[bigquery.SchemaField] = []
    if not records:
        return schema

    first_row = records[0]
    for col, value in first_row.items():
        if col in ("SHAPE", "MaskedSHAPE"):
            schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.GEOGRAPHY))
        elif isinstance(value, bool):
            schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.BOOLEAN))
        elif isinstance(value, int):
            schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.INTEGER))
        elif isinstance(value, float):
            schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.FLOAT))
        elif isinstance(value, str):
            try:
                date.fromisoformat(value)
                schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.DATE))
            except ValueError:
                try:
                    time.fromisoformat(value)
                    schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.TIME))
                except ValueError:
                    try:
                        datetime.fromisoformat(value.replace("Z", "+00:00"))
                        schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.TIMESTAMP))
                    except ValueError:
                        schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.STRING))
        else:
            schema.append(bigquery.SchemaField(col, bigquery.SqlTypeNames.STRING))

    return schema


def upload_to_bq(
    client: bigquery.Client,
    dataset_id: str,
    table_name: str,
    data: list[dict[str, Any]],
    schema: list[bigquery.SchemaField] | None = None,
) -> int:
    table_ref = client.dataset(dataset_id).table(table_name)
    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        schema=schema,
        autodetect=True if schema is None else False,
    )
    job = client.load_table_from_json(data, table_ref, job_config=job_config)
    job.result()
    print(f"Loaded {job.output_rows} rows into {dataset_id}.{table_name}.")
    return int(job.output_rows or len(data))


@functions_framework.http
def ingest_wildlife_observations(request: Any, bq_client: bigquery.Client | None = None) -> str:
    """
    HTTP Cloud Run Function entrypoint.

    Extracts raw survey records (synthetic by default for clean-room demos),
    applies column cleanup, WKT conversion, and deterministic coordinate masking,
    then loads into BigQuery for downstream SQL enrichment and governance views.
    """
    project_id = os.getenv("GCP_PROJECT_ID", "wildlife-analytics-demo")
    dataset_id = os.getenv("BQ_DATASET_ID", "wildlife_warehouse")
    table_name = os.getenv("BQ_TABLE_NAME", "wildlife_observations")

    raw_records = generate_synthetic_observations(count=50)
    raw_df = pd.DataFrame(raw_records)
    print(f"Loaded {len(raw_df)} raw observation records.")

    prepared_features = prepare_observation_features(raw_df)
    schema = infer_bq_schema(prepared_features)

    client = bq_client or bigquery.Client(project=project_id, location="US")
    upload_to_bq(client, dataset_id, table_name, prepared_features, schema=schema)

    print("Everything Loaded Successfully")
    return "complete"
