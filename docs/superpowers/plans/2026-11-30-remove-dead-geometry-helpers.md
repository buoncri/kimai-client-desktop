# Rimozione helper geometrici non usati — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rimuovere da `geometry.py` le funzioni non usate dall'app e i loro test, mantenendo `octagon_points`.

**Architecture:** Refactor puro. Nessun cambio di comportamento dell'app.

**Tech Stack:** Python 3.12, pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-remove-dead-geometry-helpers-design.md`

## Global Constraints

- Non toccare `octagon_points` né i consumatori (`tray.py`, `ui/widgets.py`).
- Non modificare README o conftest.
- Test sempre con `.venv\Scripts\python.exe -m pytest`.

## Review Focus

- `octagon_points` resta importabile e testato.
- Nessun riferimento residuo alle funzioni rimosse.
- I test rimanenti passano tutti.

---

### Task 1: Rimuovere funzioni da `geometry.py`

**Files:**
- Modify: `kemai_client/geometry.py`

- [ ] **Step 1: Eliminare le funzioni `lerp`, `polyline_length`, `polygon_area`, `circle_points`** (mantenere docstring del modulo e `octagon_points`).

- [ ] **Step 2: Commit**

```bash
git add kemai_client/geometry.py
git commit -m "refactor: rimuovi helper geometrici non usati (lerp, polyline_length, polygon_area, circle_points)"
```

---

### Task 2: Rimuovere test file associati

**Files:**
- Delete: `tests/test_lerp.py`
- Delete: `tests/test_polyline_length.py`
- Delete: `tests/test_polygon_area.py`
- Delete: `tests/test_circle_points.py`

- [ ] **Step 1: Eliminare i 4 file di test.**

- [ ] **Step 2: Eseguire i test**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: tutti i test passano (baseline ridotta).

- [ ] **Step 3: Verificare nessun riferimento residuo**

Run (PowerShell):
```powershell
Get-ChildItem -Recurse -File -Include *.py | Where-Object { $_.FullName -notmatch '\\\.venv\\' } | Select-String -Pattern "\blerp\b|\bpolyline_length\b|\bpolygon_area\b|\bcircle_points\b" | Select-Object -ExpandProperty Path | Sort-Object -Unique
```
Expected: solo `kemai_client/geometry.py` (definizione rimasta? no) → nessun output.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "test: rimuovi test per helper geometrici non usati"
```