# Fix _overlaps_15min e test deterministici — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Correggere il roll-over di giorno in `_overlaps_15min` e rendere i test deterministici tramite un orologio da parete iniettabile.

**Architecture:** Aggiungo `wall_clock` al costruttore (analogamente a `clock`), fisso il calcolo con `timedelta`, e riscrivo `TestOverlap` con tempi espliciti.

**Tech Stack:** Python 3.12, pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-fix-overlap-15min-design.md`

## Global Constraints

- Non cambiare la logica di business (arrotondamento a 15 min).
- Tutti i test devono passare (nessun fallimento).
- Test sempre con `.venv\Scripts\python.exe -m pytest`.

## Review Focus

- Il roll-over di giorno (23:55 → 00:00) non solleva eccezioni.
- I test `TestOverlap` sono deterministici (nessuna flakiness).
- L'iniezione di `wall_clock` non rompe i test esistenti (default = `datetime.datetime.now`).

---

### Task 1: Aggiungere `wall_clock` al controller

**Files:**
- Modify: `kemai_client/controller.py`

- [ ] **Step 1: Aggiungere parametro al costruttore**

In `AppController.__init__`, aggiungere parametro `wall_clock: Callable[[], datetime.datetime] = datetime.datetime.now` e assegnare `self._wall_clock = wall_clock`.

- [ ] **Step 2: Usare `self._wall_clock()` in `check_active_session`**

Sostituire `now_wall = datetime.datetime.now()` con `now_wall = self._wall_clock()`.

- [ ] **Step 3: Usare `self._wall_clock()` in `start` (begin)**

Sostituire `begin = datetime.datetime.now()` con `begin = self._wall_clock()`.

- [ ] **Step 4: Commit**

```bash
git add kemai_client/controller.py
git commit -m "feat: aggiungi wall_clock iniettabile al controller"
```

---

### Task 2: Fix `_overlaps_15min`

**Files:**
- Modify: `kemai_client/controller.py`

- [ ] **Step 1: Cambiare firma e logica**

```python
def _overlaps_15min(self, begin: datetime.datetime, now: datetime.datetime | None = None) -> bool:
    if now is None:
        now = self._wall_clock()
    minutes = begin.minute
    remainder = minutes % 15
    if remainder == 0:
        next_minute = minutes
    else:
        next_minute = minutes - remainder + 15
    # timedelta gestisce il roll-over di ora e di giorno.
    rounded = begin + datetime.timedelta(minutes=next_minute - minutes)
    return rounded <= now
```

- [ ] **Step 2: Aggiornare la chiamata in `start()`**

`self._overlaps_15min(begin)` (invariata, usa wall_clock di default).

- [ ] **Step 3: Commit**

```bash
git add kemai_client/controller.py
git commit -m "fix: _overlaps_15min usa timedelta per roll-over di giorno"
```

---

### Task 3: Riscrivere `TestOverlap` in modo deterministico

**Files:**
- Modify: `tests/test_controller.py` (classe `TestOverlap`)

- [ ] **Step 1: Riscrivere i test usando `wall_clock` fisso**

Per ogni test, costruire il controller con `wall_clock=lambda: fixed_now` e passare `begin` espliciti. Esempio:

```python
fixed_now = datetime.datetime(2026, 11, 30, 14, 5, 0)
ctrl, client = _ready_controller(wall_clock=lambda: fixed_now)
...
past_begin = fixed_now - datetime.timedelta(minutes=10)
client.set_active_timesheet({"id": 1, "begin": past_begin.strftime("%Y-%m-%d %H:%M:%S")})
with pytest.raises(RuntimeError):
    ctrl.start()
```

Riscrivere tutti e 4 i test (`test_start_fails_when_active_session_overlaps`, `test_start_succeeds_when_no_overlap`, `test_start_exactly_on_15min_boundary`, `test_start_with_no_active_session`) con tempi espliciti e iniettando `wall_clock`.

- [ ] **Step 2: Eseguire i test**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: tutti passano.

- [ ] **Step 3: Commit**

```bash
git add tests/test_controller.py
git commit -m "test: rendi TestOverlap deterministico con wall_clock iniettabile"
```

---

### Task 4: Verifica finale

- [ ] **Step 1: Suite completa**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: tutti i test passano (0 fallimenti).

- [ ] **Step 2: Verifica roll-over di giorno (test manuale opzionale)**

Run a quick Python check that `_overlaps_15min` with begin=23:55 and now=00:05 next day returns True without exception.

- [ ] **Step 3: Commit di verifica se necessario**

```bash
git add -A
git commit -m "chore: verifica finale fix overlap 15min"
```