# Naming composizione — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Rinominare 4 nomi generici nella composizione.

**Spec:** `docs/superpowers/specs/2026-12-01-naming-composition-design.md`

## Global Constraints
- Test: `.venv\Scripts\python.exe -m pytest` → tutti passano.
- Commit dopo ogni task.

---

### Task 1: tray.py
- `close_behaviour` → `close_behavior`
- `toggle_label` → `toggle_menu_label`

### Task 2: app.py
- `make_close_handler` → `create_close_handler`
- Aggiornare chiamata a `close_behaviour` → `close_behavior`

### Task 3: config.py
- `default_path` → `get_default_path`
- Aggiornare chiamate interne

### Task 4: Aggiornare test e tools
- test_app.py, test_tray.py, test_config.py, test_settings_dialog.py, conftest.py, tools/verify_fix.py

### Task 5: Verifica
- Eseguire test.
- Commit.