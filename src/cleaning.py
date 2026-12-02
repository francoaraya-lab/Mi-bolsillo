from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd


def parse_clp_amount(value: object) -> float | None:
    """Convierte montos como '-380.000', '-4500' o '950000' a float."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text:
        return None

    # Elimina símbolos de moneda, espacios y puntos de miles (ej. -380.000 -> -380000)
    cleaned = re.sub(r"[^\d,-]", "", text)
    if not cleaned or cleaned in {"-", ","}:
        return None

    # Si hay coma decimal y no punto, cambia coma por punto; si hay puntos de miles, quítalos
    if "," in cleaned and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
    else:
        cleaned = cleaned.replace(".", "").replace(",", ".")

    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_mixed_date(value: object) -> str | None:
    """Normaliza fechas mezcladas a formato ISO YYYY-MM-DD; retorna None si falla."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    raw = str(value).strip()
    if not raw:
        return None

    # Intenta formatos explícitos comunes (día/mes/año o año/mes/día)
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%Y.%m.%d",
        "%d/%m/%y",
        "%d-%m-%y",
    ]
    for fmt in formats:
        try:
            dt = pd.to_datetime(raw, format=fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

    parsed = pd.to_datetime(raw, errors="coerce", dayfirst=True)
    if pd.isna(parsed):
        return None
    return parsed.strftime("%Y-%m-%d")


def clean_merchant_description(description: object) -> str:
    """Limpia prefijos de POS/transferencia, códigos de referencia y exceso de espacios."""
    if description is None or (isinstance(description, float) and pd.isna(description)):
        return ""
    text = str(description).upper().strip()
    text = re.sub(r"\*[A-Z0-9_-]+", " ", text)
    text = re.sub(
        r"\b(COMPRA POS|COMPRA NACIONAL|COMPRA INTERNACIONAL|CARGO AUTOMATICO|TRANSFERENCIA ENVIADA)\b",
        " ",
        text,
    )
    text = re.sub(r"\b\d{3,}\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_rules(rules_path: str | Path) -> tuple[str, list[dict]]:
    """Carga categorías, tipo de movimiento y palabras clave desde JSON."""
    with Path(rules_path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    default_category = data.get("default_category", "Por revisar")
    rules = data.get("rules", [])
    return default_category, rules


def categorize_transaction(
    merchant_clean: str,
    amount: float | None,
    default_category: str,
    rules: list[dict],
) -> tuple[str, str]:
    """Asigna (categoria, tipo_gasto) según palabras clave o signo del monto."""
    upper_desc = merchant_clean.upper()
    for rule in rules:
        keywords = [kw.upper() for kw in rule.get("keywords", [])]
        if any(kw in upper_desc for kw in keywords):
            return rule["category"], rule.get("type", "variable")

    if amount is not None and amount > 0:
        return "Ingresos", "ingreso"

    return default_category, "por_revisar"


def clean_transactions_df(df: pd.DataFrame, rules_path: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Limpia y separa transacciones válidas vs. filas enviadas a cuarentena."""
    default_category, rules = load_rules(rules_path)
    work = df.copy()

    work["fecha_limpia"] = work["fecha"].apply(parse_mixed_date)
    work["monto_limpio"] = work["monto"].apply(parse_clp_amount)
    work["comercio_limpio"] = work["descripcion"].apply(clean_merchant_description)
    work["moneda_limpia"] = work["moneda"].fillna("CLP").astype(str).str.strip().str.upper()
    work["cuenta_limpia"] = work["cuenta"].fillna("Sin cuenta").astype(str).str.strip()

    # Identifica duplicados exactos por fecha normalizada, comercio limpio y monto
    dup_mask = (
        work.duplicated(
            subset=["fecha_limpia", "comercio_limpio", "monto_limpio"],
            keep="first",
        )
        & work["fecha_limpia"].notna()
        & work["monto_limpio"].notna()
    )

    invalid_reasons: list[str] = []
    for idx, row in work.iterrows():
        reasons: list[str] = []
        if pd.isna(row["fecha_limpia"]):
            reasons.append("fecha_invalida")
        if pd.isna(row["monto_limpio"]):
            reasons.append("monto_invalido_o_nulo")
        if not row["comercio_limpio"]:
            reasons.append("descripcion_vacia")
        if bool(dup_mask.loc[idx]):
            reasons.append("duplicado")
        invalid_reasons.append(";".join(reasons))

    work["motivo_cuarentena"] = invalid_reasons
    quarantine_df = work[work["motivo_cuarentena"] != ""].copy()
    valid_df = work[work["motivo_cuarentena"] == ""].copy()

    categories: list[str] = []
    movement_types: list[str] = []
    for _, row in valid_df.iterrows():
        cat, mtype = categorize_transaction(
            merchant_clean=row["comercio_limpio"],
            amount=row["monto_limpio"],
            default_category=default_category,
            rules=rules,
        )
        categories.append(cat)
        movement_types.append(mtype)

    valid_df["categoria"] = categories
    valid_df["tipo_movimiento"] = movement_types
    valid_df["es_egreso"] = valid_df["monto_limpio"] < 0
    valid_df["monto_abs"] = valid_df["monto_limpio"].abs()

    curated_cols = [
        "tx_id",
        "fecha_limpia",
        "comercio_limpio",
        "descripcion",
        "monto_limpio",
        "monto_abs",
        "es_egreso",
        "moneda_limpia",
        "cuenta_limpia",
        "categoria",
        "tipo_movimiento",
    ]
    return valid_df[curated_cols].reset_index(drop=True), quarantine_df.reset_index(drop=True)