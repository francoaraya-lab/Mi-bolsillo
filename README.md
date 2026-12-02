@'
# Proyecto - Mi Bolsillo

Pipeline modular de Ingeniería de Datos en Python para limpiar, validar, categorizar y almacenar transacciones financieras personales (con soporte para fechas en distintos formatos y montos en CLP).

## Estructura del proyecto

- `src/cleaning.py`: Normalización de fechas, montos CLP y comercios; detección de duplicados; cuarentena y categorización por reglas JSON.
- `src/storage.py`: Guardado local en CSV (`data/processed/` y `data/quarantine/`) y subida opcional a AWS S3 o Azure Blob Storage.
- `src/pipeline.py`: Orquestador por línea de comandos (`CLI`) del flujo completo.
- `data/categories_rules.json`: Reglas de categorías, palabras clave y tipo de movimiento.
- `data/sample_raw_transactions.csv`: Datos de ejemplo para pruebas.
- `tests/test_cleaning.py`: Pruebas unitarias con `pytest`.
- `sql/`: Consultas y modelos SQL para análisis.

## Instalación

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt