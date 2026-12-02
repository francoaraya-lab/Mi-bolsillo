from pathlib import Path

import pandas as pd
import pytest

from src.cleaning import clean_transactions_df, parse_clp_amount, parse_mixed_date
from src.validator import validate_curated_records


@pytest.mark.parametrize(
    "raw_val,expected",
    [
        ("-4500", -4500.0),
        ('"-380.000"', -380000.0),
        ("950000", 950000.0),
        ("", None),
        (None, None),
    ],
)
def test_parse_clp_amount(raw_val, expected):
    assert parse_clp_amount(raw_val) == expected


@pytest.mark.parametrize(
    "raw_date,expected",
    [
        ("2026-10-01", "2026-10-01"),
        ("02/10/2026", "2026-10-02"),
        ("2026/10/03", "2026-10-03"),
        ("04-10-2026", "2026-10-04"),
        ("2026.10.07", "2026-10-07"),
        ("08/10/26", "2026-10-08"),
        ("fecha_invalida", None),
    ],
)
def test_parse_mixed_date(raw_date, expected):
    assert parse_mixed_date(raw_date) == expected


def test_clean_sample_dataset_quarantine_and_duplicates():
    root = Path(__file__).resolve().parents[1]
    csv_path = root / "data" / "sample_raw_transactions.csv"
    rules_path = root / "data" / "categories_rules.json"

    df = pd.read_csv(csv_path, dtype=str)
    valid_df, quarantine_df = clean_transactions_df(df, rules_path)

    # En el dataset de 25 filas: TX013 (fecha), TX018 (monto) y TX006 (duplicado) van a cuarentena
    assert len(quarantine_df) == 3
    assert len(valid_df) == 22
    assert set(quarantine_df["tx_id"]) == {"TX006", "TX013", "TX018"}

    # Comercio sin regla cae en 'Por revisar'
    almacen_row = valid_df[valid_df["tx_id"] == "TX024"].iloc[0]
    assert almacen_row["categoria"] == "Por revisar"

    # Validación Pydantic pasa en todos los registros limpios
    accepted, rejected = validate_curated_records(valid_df.to_dict(orient="records"))
    assert len(accepted) == 22
    assert len(rejected) == 0