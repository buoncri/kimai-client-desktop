# Revisione B Priorità 4 — Naming helper — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Rinominare 2 simboli incoerenti nei moduli helper.

**Spec:** `docs/superpowers/specs/2026-12-02-naming-priority4-helpers-design.md`

## Global Constraints
- Non toccare `models.display`, `tools/`, né le stringhe visibili all'utente.
- Test: `.venv\Scripts\python.exe -m pytest` → tutti passano (baseline 268).
- Commit dopo ogni task.

---

### Task 1: logging_setup.py

**Files:**
- Modify: `kemai_client/logging_setup.py`
- Modify: `tests/test_logging.py`

- [ ] **Step 1:** Rinominare `default_log_path` → `get_default_log_path` (def, chiamata dentro `setup_logging`, docstring).
- [ ] **Step 2:** Aggiornare import e chiamate in `tests/test_logging.py` (incluso il commento).
- [ ] **Step 3:** Commit.

### Task 2: i18n.py

**Files:**
- Modify: `kemai_client/i18n.py`
- Modify: `kemai_client/ui/settings_window.py`
- Modify: `tests/test_i18n.py`

- [ ] **Step 1:** Rinominare la chiave `chk_verify_tls` → `chk_ignore_tls` nel dizionario `STRINGS`.
- [ ] **Step 2:** Aggiornare `t("chk_verify_tls")` in `settings_window.py`.
- [ ] **Step 3:** Aggiornare le due occorrenze in `tests/test_i18n.py`.
- [ ] **Step 4:** Commit.

### Task 3: Verifica

- [ ] **Step 1:** Eseguire `.venv\Scripts\python.exe -m pytest -q`. Expected: 268 passed.
- [ ] **Step 2:** Cercare `default_log_path` e `chk_verify_tls` nel repo: zero residui.
- [ ] **Step 3:** Commit di verifica solo se ci sono modifiche residue.
