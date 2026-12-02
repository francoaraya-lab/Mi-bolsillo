from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class CuratedTransaction(BaseModel):
    tx_id: str = Field(..., min_length=1)
    fecha_limpia: date
    comercio_limpio: str = Field(..., min_length=1)
    descripcion: str
    monto_limpio: float
    monto_abs: float = Field(..., ge=0)
    es_egreso: bool
    moneda_limpia: str = Field(..., min_length=3, max_length=5)
    cuenta_limpia: str = Field(..., min_length=1)
    categoria: str = Field(..., min_length=1)
    tipo_movimiento: Literal["fijo", "variable", "ingreso", "por_revisar"]

    @field_validator("monto_abs")
    @classmethod
    def check_abs_matches_amount(cls, v: float, info) -> float:
        monto = info.data.get("monto_limpio")
        if monto is not None and round(abs(monto), 2) != round(v, 2):
            raise ValueError("monto_abs no coincide con el valor absoluto de monto_limpio")
        return v


def validate_curated_records(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """Valida una lista de dicts; devuelve (validos, rechazados_esquema)."""
    accepted: list[dict] = []
    rejected: list[dict] = []

    for rec in records:
        try:
            validated = CuratedTransaction(**rec)
            payload = validated.model_dump()
            payload["fecha_limpia"] = payload["fecha_limpia"].isoformat()
            accepted.append(payload)
        except Exception as exc:
            rejected.append({**rec, "error_esquema": str(exc)})

    return accepted, rejected