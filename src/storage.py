from __future__ import annotations

import os
from pathlib import Path

import pandas as pd


def save_pipeline_outputs(
    valid_df: pd.DataFrame,
    quarantine_df: pd.DataFrame,
    processed_dir: str | Path = "data/processed",
    quarantine_dir: str | Path = "data/quarantine",
    base_name: str = "transactions",
) -> dict[str, Path]:
    """Guarda los datos curados y los de cuarentena en disco en formato CSV."""
    out_processed = Path(processed_dir)
    out_quarantine = Path(quarantine_dir)
    out_processed.mkdir(parents=True, exist_ok=True)
    out_quarantine.mkdir(parents=True, exist_ok=True)

    valid_path = out_processed / f"{base_name}_curated.csv"
    quarantine_path = out_quarantine / f"{base_name}_quarantine.csv"

    valid_df.to_csv(valid_path, index=False, encoding="utf-8")
    quarantine_df.to_csv(quarantine_path, index=False, encoding="utf-8")

    return {
        "curated": valid_path,
        "quarantine": quarantine_path,
    }


def upload_to_s3(
    file_paths: dict[str, Path],
    bucket_name: str,
    prefix: str = "mi-bolsillo",
    region_name: str | None = None,
) -> dict[str, str]:
    """Sube archivos locales a un bucket de AWS S3 y retorna sus URIs s3://."""
    if not bucket_name:
        raise ValueError("Debes indicar un nombre de bucket de S3.")

    try:
        import boto3
    except ImportError as exc:
        raise ImportError("Falta instalar boto3. Ejecuta: pip install boto3") from exc

    resolved_region = region_name or os.getenv("AWS_DEFAULT_REGION") or os.getenv("AWS_REGION")
    s3_client = boto3.client("s3", region_name=resolved_region) if resolved_region else boto3.client("s3")

    clean_prefix = prefix.strip("/")
    uploaded: dict[str, str] = {}

    for key, local_path in file_paths.items():
        path_obj = Path(local_path)
        if not path_obj.exists():
            raise FileNotFoundError(f"No existe el archivo para subir a S3: {path_obj}")

        s3_key = f"{clean_prefix}/{key}/{path_obj.name}" if clean_prefix else f"{key}/{path_obj.name}"
        s3_client.upload_file(str(path_obj), bucket_name, s3_key)
        uploaded[key] = f"s3://{bucket_name}/{s3_key}"

    return uploaded


def upload_to_azure_blob(
    file_paths: dict[str, Path],
    container_name: str,
    connection_string: str | None = None,
    prefix: str = "mi-bolsillo",
) -> dict[str, str]:
    """Sube archivos locales a un contenedor de Azure Blob Storage."""
    if not container_name:
        raise ValueError("Debes indicar un nombre de contenedor de Azure Blob.")

    conn_str = connection_string or os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not conn_str:
        raise ValueError(
            "Falta la cadena de conexión. Define AZURE_STORAGE_CONNECTION_STRING o pásala por parámetro."
        )

    try:
        from azure.storage.blob import BlobServiceClient
    except ImportError as exc:
        raise ImportError(
            "Falta instalar azure-storage-blob. Ejecuta: pip install azure-storage-blob"
        ) from exc

    service_client = BlobServiceClient.from_connection_string(conn_str)
    container_client = service_client.get_container_client(container_name)
    if not container_client.exists():
        container_client.create_container()

    clean_prefix = prefix.strip("/")
    uploaded: dict[str, str] = {}

    for key, local_path in file_paths.items():
        path_obj = Path(local_path)
        if not path_obj.exists():
            raise FileNotFoundError(f"No existe el archivo para subir a Azure Blob: {path_obj}")

        blob_name = f"{clean_prefix}/{key}/{path_obj.name}" if clean_prefix else f"{key}/{path_obj.name}"
        with path_obj.open("rb") as data:
            container_client.upload_blob(name=blob_name, data=data, overwrite=True)
        uploaded[key] = f"azure://{container_name}/{blob_name}"

    return uploaded