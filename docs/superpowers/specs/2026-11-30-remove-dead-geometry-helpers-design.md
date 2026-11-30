# Design: Rimozione helper geometrici non usati (Intervento 2/3)

**Data:** 2026-11-30
**Obiettivo:** Ridurre la superficie di codice confondente rimuovendo funzioni geometriche generiche non usate dall'app.

## Scopo

Rimuovere da `kemai_client/geometry.py` le funzioni non usate dall'app:
- `lerp`
- `polyline_length`
- `polygon_area`
- `circle_points`

Mantenere `octagon_points` (usata da `tray.py` e `ui/widgets.py`).

Rimuovere i test file associati:
- `tests/test_lerp.py`
- `tests/test_polyline_length.py`
- `tests/test_polygon_area.py`
- `tests/test_circle_points.py`

`tests/test_geometry.py` resta (testa `octagon_points`).

## Non-obiettivi

- Non toccare `octagon_points` né i suoi consumatori.
- Non rimuovere script in `tools/` (intervento separato, se mai).
- Non modificare README o conftest.

## Verifica

- `.\.venv\Scripts\python.exe -m pytest -q` → tutti i test passano (baseline scende di N test).
- `octagon_points` importabile e testato.
- Nessun riferimento residuo a `lerp`/`polyline_length`/`polygon_area`/`circle_points` nel progetto (esclusi `.venv`).