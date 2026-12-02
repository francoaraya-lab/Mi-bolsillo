from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.cleaning import clean_transactions_df
from src.storage import save_pipeline_outputs, upload_to_azure_blob, upload_to_s3


def run_pipeline(
    input_csv: str | Path = "data/sample_raw_transactions.csv",
    rules_path: str | Path = "data/categories_rules.json",
    processed_dir: str | Path = "data/processed",
    quarantine_dir: str | Path = "data/quarantine",
    cloud_provider: str | None = None,
    s3_bucket: str | None = None,
    azure_container: str | None = None,
    cloud_prefix: str = "mi-bolsillo",
) -> dict[str, object]:
    """Ejecuta limpieza, guardado local y subida opcional a la nube."""
    csv_file = Path(input_csv)
    if not csv_file.exists():
        raise FileNotFoundError(f"No se encontró el archivo de entrada: {csv_file}")

    raw_df = pd.read_csv(csv_file, dtype=str)
    valid_df, quarantine_df = clean_transactions_df(raw_df, rules_path=rules_path)

    output_paths = save_pipeline_outputs(
        valid_df=valid_df,
        quarantine_df=quarantine_df,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
        base_name=csv_file.stem,
    )

    uploaded_paths: dict[str, str] = {}
    provider = (cloud_provider or "").strip().lower()
    if provider == "s3":
        uploaded_paths = upload_to_s3(
            file_paths=output_paths,
            bucket_name=s3_bucket or "",
            prefix=cloud_prefix,
        )
    elif provider == "azure":
        uploaded_paths = upload_to_azure_blob(
            file_paths=output_paths,
            container_name=azure_container or "",
            prefix=cloud_prefix,
        )
    elif provider:
        raise ValueError(f"Proveedor en la nube no soportado: {cloud_provider}")

    return {
        "total_raw": len(raw_df),
        "total_valid": len(valid_df),
        "total_quarantine": len(quarantine_df),
        "outputs": output_paths,
        "uploaded": uploaded_paths,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline de limpieza de transacciones - Proyecto Mi Bolsillo")
    parser.add_argument("--input", default="data/sample_raw_transactions.csv", help="Ruta al CSV crudo")
    parser.add_argument("--rules", default="data/categories_rules.json", help="Ruta al JSON de reglas")
    parser.add_argument("--processed-dir", default="data/processed", help="Carpeta de salida curada")
    parser.add_argument("--quarantine-dir", default="data/quarantine", help="Carpeta de salida de cuarentena")
    parser.add_argument("--cloud", choices=["s3", "azure"], default=None, help="Destino opcional en la nube")
    parser.add_argument("--s3-bucket", default=None, help="Nombre del bucket S3")
    parser.add_argument("--azure-container", default=None, help="Nombre del contenedor Azure Blob")
    parser.add_argument("--cloud-prefix", default="mi-bolsillo", help="Prefijo de carpeta en la nube")
    args = parser.parse_args()

    summary = run_pipeline(
        input_csv=args.input,
        rules_path=args.rules,
        processed_dir=args.processed_dir,
        quarantine_dir=args.quarantine_dir,
        cloud_provider=args.cloud,
        s3_bucket=args.s3_bucket,
        azure_container=args.azure_container,
        cloud_prefix=args.cloud_prefix,
    )

    print(f"Filas leídas:     {summary['total_raw']}")
    print(f"Filas válidas:    {summary['total_valid']}")
    print(f"Filas cuarentena: {summary['total_quarantine']}")
    print(f"Curado guardado:  {summary['outputs']['curated']}")
    print(f"Cuarentena en:    {summary['outputs']['quarantine']}")
    if summary["uploaded"]:
        for k, remote_uri in summary["uploaded"].items():
            print(f"Subido ({k}):     {remote_uri}")


if __name__ == "__main__":
    main()