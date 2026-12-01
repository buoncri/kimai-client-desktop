# Revisione B Priorità 1 — Nomi generici interni — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Rinominare variabili interne generiche in controller.py e client.py per migliorare leggibilità.

**Architecture:** Refactor puro, nessun cambio di API o comportamento.

**Spec:** `docs/superpowers/specs/2026-12-01-naming-priority1-internals-design.md`

## Global Constraints
- Non modificare metodi pubblici, test o UI.
- Test: `.venv\Scripts\python.exe -m pytest` → tutti passano.

---

### Task 1: Rinominare in controller.py

**Files:**
- Modify: `kemai_client/controller.py`

- [ ] **Step 1:** In `check_active_session`, rinominare `data` → `payload`.
- [ ] **Step 2:** In `start`, rinominare `active` → `active_timesheet` (o `payload`).
- [ ] **Step 3:** Commit.

### Task 2: Rinominare in client.py

**Files:**
- Modify: `kemai_client/api/client.py`

- [ ] **Step 1:** Verificare se ci sono variabili generiche (`data`, `log`, `error`, `cfg`) da rinominare. Rinominare se presenti.
- [ ] **Step 2:** Commit.

### Task 3: Verifica

- [ ] **Step 1:** Eseguire test. Expected: tutti passano.
- [ ] **Step 2:** Commit di verifica se necessario.