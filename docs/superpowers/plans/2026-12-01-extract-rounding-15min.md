# Estrarre arrotondamento 15 min — Implementation Plan (micro-test)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Estrarre la logica di arrotondamento a 15 min da `_overlaps_15min` in una funzione pura `round_up_to_15min`.

**Architecture:** Refactor puro. Aggiungere funzione pura in controller.py, chiamarla da `_overlaps_15min`. Aggiungere test.

**Spec:** `docs/superpowers/specs/2026-12-01-extract-rounding-15min-design.md`

## Global Constraints
- Nessun cambio di comportamento.
- Test: `.venv\Scripts\python.exe -m pytest` → tutti passano.

---

### Task 1: Aggiungere `round_up_to_15min` e aggiornare `_overlaps_15min`

**Files:**
- Modify: `kemai_client/controller.py`

- [ ] **Step 1: Aggiungere funzione pura**

```python
def round_up_to_15min(begin: datetime.datetime) -> datetime.datetime:
    base = begin.replace(second=0, microsecond=0)
    minutes = base.minute
    remainder = minutes % 15
    next_minute = minutes if remainder == 0 else minutes - remainder + 15
    return base + datetime.timedelta(minutes=next_minute - base.minute)
```

- [ ] **Step 2: Aggiornare `_overlaps_15min` per usare la funzione.**

- [ ] **Step 3: Commit**

### Task 2: Aggiungere test

**Files:**
- Modify: `tests/test_controller.py`

- [ ] **Step 1: Aggiungere test per `round_up_to_15min` (es. 13:59:30 → 14:00:00, 23:55 → 00:00).**

- [ ] **Step 2: Eseguire test.**

- [ ] **Step 3: Commit.**