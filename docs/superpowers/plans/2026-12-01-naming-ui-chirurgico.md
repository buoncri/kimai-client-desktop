# Naming UI chirurgico — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Rinominare 4 nomi incoerenti nell'UI.

**Spec:** `docs/superpowers/specs/2026-12-01-naming-ui-chirurgico-design.md`

## Global Constraints
- Test: `.venv\Scripts\python.exe -m pytest` → tutti passano.
- Commit dopo ogni task.

---

### Task 1: Rinominare in main_window.py
- `_select_by_id` → `_select_item_by_id` (def + 3 chiamate).

### Task 2: Rinominare in widgets.py
- `StopButton._on_press` → `_handle_click` (def + bind).

### Task 3: Rinominare in project_dialog.py
- `_name_empty` → `_is_name_empty` (tutte le occorrenze).

### Task 4: Rinominare in settings_window.py
- `_chk_tls_ignore` → `_chk_ignore_tls` (tutte le occorrenze).

### Task 5: Aggiornare test_main_window.py
- Import e chiamata `_select_by_id` → `_select_item_by_id`.

### Task 6: Verifica
- Eseguire test. Expected: tutti passano.
- Commit.