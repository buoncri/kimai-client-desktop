# Documentazione onboarding junior — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Creare `docs/onboarding/` (5 file) per rendere il repo comprensibile a un dev junior: mappa, flusso, convenzioni, glossario, primo esercizio.

**Tipo:** solo documentazione. Nessuna modifica a codice o test.

## Global Constraints
- Lingua: italiano. Formato: Markdown, diagrammi solo ASCII (niente immagini o dipendenze).
- Ogni affermazione su file/simboli/comandi deve essere verificata leggendo il codice: **non inventare** path, funzioni o comportamenti.
- Non modificare `kemai_client/`, `tests/`, `tools/`, né altri documenti. Unica eccezione: aggiungere la sezione "Per sviluppatori" in `README.md` (Task 3).
- Test: `.venv\Scripts\python.exe -m pytest -q` → 268 passed.
- **Un commit separato per ogni Task** (non un commit unico finale).

## Letture obbligatorie prima di scrivere
`README.md`, `requirements.txt`, `run_kimai.bat`, `kemai_client/app.py`, `controller.py`, `api/client.py`, `api/endpoints.py`, `api/errors.py`, `config.py`, `exit_handler.py`, `logging_setup.py`, `constants.py`, `i18n.py`, `models.py`, `geometry.py`, `tray.py`, tutti i file in `kemai_client/ui/`, `tests/conftest.py`.

## Fatti già verificati (usarli, non riscriverli a memoria)
- Moduli: `kemai_client/` = `app.py`, `__main__.py`, `controller.py`, `config.py`, `constants.py`, `exit_handler.py`, `geometry.py`, `i18n.py`, `logging_setup.py`, `models.py`, `tray.py`; `api/` = `client.py`, `endpoints.py`, `errors.py`; `ui/` = `main_window.py`, `settings_window.py`, `project_dialog.py`, `widgets.py`.
- `AppController` espone tra gli altri: `connect`, `set_client`, `load_customers`, `select_customer`, `select_project`, `select_activity`, `can_start`, `start`, `stop`, `toggle`, `is_running`, `elapsed_seconds`, `started_at_label`, `create_project`, `check_active_session`, `apply_config`, `subscribe`, `notify`.
- `KimaiClient` espone: `get_version`, `test_connection`, `list_customers`, `list_projects`, `list_activities`, `start_timesheet`, `stop_timesheet`, `create_project`, `get_active_timesheet`.
- `exit_handler.exit_sequence(controller, root, tray)` è l'unica uscita dell'app.
- `tray`: `close_behavior`, `toggle_menu_label`, `build_icon`, `TrayIcon`, `build_menu`.
- `app`: `bootstrap_after_settings`, `create_close_handler`, `main`.
- Persistenza: config `%APPDATA%\KimaiClient\config.json`; log `%APPDATA%\KimaiClient\kimai.log` (512 KB, 3 backup).
- Costanti globali in `constants.py`: `DEFAULT_TIMEOUT`, `WINDOW_WIDTH`, `WINDOW_HEIGHT`, `START_TICK_DELAY_MS`, `ICON_SIZE`. `DEFAULT_PAGE_SIZE` resta in `api/endpoints.py`.
- Test: una sola root Tkinter per sessione (`tests/conftest.py`), helper `_ready_controller` in `tests/test_controller.py`, `wall_clock` iniettabile per i test dell'overlap.

---

### Task 1: `docs/onboarding/README.md` + `docs/onboarding/architecture.md`

**Files:**
- Create: `docs/onboarding/README.md`
- Create: `docs/onboarding/architecture.md`

**Step 1 — `README.md` onboarding:**
- Cosa fa l'app (client desktop Kimai, time tracking) e a chi serve.
- Prerequisiti (Python 3.10+, Windows) e comandi reali: creare `.venv`, installare `requirements.txt`, avviare `python -m kemai_client`, eseguire i test.
- "Ordine di lettura": link relativi a `architecture.md`, `conventions.md`, `glossary.md`, `first-task.md`.
- Una riga su dove sta la configurazione utente e che il token non va mai committato.

**Step 2 — `architecture.md`:**
- Tabella "modulo → responsabilità" con tutti i moduli elencati sopra (una riga ciascuno).
- Diagramma ASCII del flusso dati: `UI (Tkinter) -> AppController -> KimaiClient -> requests -> API Kimai`, e ritorno via `notify()` / callback.
- Regola architetturale: la UI non chiama mai l'API direttamente; le stringhe passano da `i18n`; i path API solo da `endpoints.py`.
- Flusso di avvio: `__main__` -> `app.main()` -> config/settings -> `MainWindow` + `TrayIcon`.
- Flusso di chiusura: tutte le uscite passano da `exit_sequence` (stop timesheet, stop tray, destroy).
- Threading: Tkinter nel main thread; pystray in un thread daemon dedicato che chiama `icon.run(setup)` (attenzione: `run_detached()` NON viene usato — aprirebbe un thread interno non daemon).
- Dove finiscono config e log (path reali) e rotazione log.
- Se un'affermazione del `README.md` non corrisponde al codice, documenta il comportamento reale (con riferimento al file) e segnala la discrepanza nel report: non correggere il README in questo task.

**Step 3:** `.venv\Scripts\python.exe -m pytest -q` (solo per confermare che nulla è rotto), poi commit:
`docs(onboarding): aggiungi README e mappa architettura`

---

### Task 2: `docs/onboarding/conventions.md` + `docs/onboarding/glossary.md`

**Files:**
- Create: `docs/onboarding/conventions.md`
- Create: `docs/onboarding/glossary.md`

**Step 1 — `conventions.md`** (ogni regola con un esempio reale del repo):
- Naming: classi `CamelCase`, funzioni/variabili `snake_case`, private `_snake_case`, costanti `UPPER_SNAKE_CASE`; getter con prefisso `get_`; handler eventi `_handle_*`; spelling americano (`behavior`).
- Errori: le eccezioni API sono `KimaiError` (`api/errors.py`); il controller le traduce con `_handle_kimai_error`; `log_exception` scrive lo stack sul file e restituisce il messaggio breve per l'utente; il token non deve mai finire nei log.
- Stringhe: mai hardcoded nella UI; chiavi in `i18n.STRINGS`; aggiungere una chiave richiede di aggiornare `tests/test_i18n.py`.
- Test: pytest, `_ready_controller`, root Tk condivisa, `wall_clock` iniettabile per il tempo; nessun test che dipenda dall'ora reale.
- Costanti: numeri magici in `constants.py` se globali; costanti di dominio nel modulo che le possiede.
- Git/commit: messaggi `tipo(area): descrizione`, un commit per task.

**Step 2 — `glossary.md`:**
Tabella termine → significato, almeno: Kimai, timesheet, customer, project, activity, selezione a cascata, timesheet attivo, overlap 15 min, tray/vassoio, token API, TLS/verify_tls, config, wall_clock, `exit_sequence`.

**Step 3:** commit:
`docs(onboarding): aggiungi convenzioni e glossario`

---

### Task 3: `docs/onboarding/first-task.md` + link nel README principale

**Files:**
- Create: `docs/onboarding/first-task.md`
- Modify: `README.md` (solo nuova sezione, in fondo prima di "Licenza")

**Step 1 — `first-task.md`:** esercizio guidato e verificabile, da NON eseguire ora:
- Obiettivo: aggiungere una nuova etichetta utente passando da `i18n` (esempio concreto con una chiave nuova e il punto esatto in cui usarla in `ui/`).
- Passi: aggiungere la chiave in `i18n.STRINGS`, usarla con `t("...")`, aggiornare `tests/test_i18n.py`, eseguire pytest.
- Checklist finale: nessuna stringa hardcoded, nessuna modifica a `tools/`, test verdi, commit con messaggio coerente.
- "Dove guardare se qualcosa non torna": tabella sintomo → file/strumento (es. errore API → `api/client.py` + `logging_setup.py`; UI che non si aggiorna → `controller.notify`/`subscribe`; chiusura che non funziona → `exit_handler.py`).

**Step 2 — `README.md`:** aggiungere prima di `## Licenza`:
```markdown
## Per sviluppatori

Guida di onboarding per chi entra nel progetto: [`docs/onboarding/README.md`](docs/onboarding/README.md).
```
Nessun'altra modifica al README.

**Step 3:** commit:
`docs(onboarding): aggiungi primo esercizio e link dal README`

---

### Task 4: Verifica finale

- [ ] **Step 1:** I 5 file esistono in `docs/onboarding/`.
- [ ] **Step 2:** Tutti i link relativi tra i file risolvono; i comandi citati esistono nel repo.
- [ ] **Step 3:** `.venv\Scripts\python.exe -m pytest -q` → 268 passed.
- [ ] **Step 4:** `git status` pulito; nessun file di codice/test modificato (`git diff --stat` deve mostrare solo `docs/onboarding/` e `README.md`).
