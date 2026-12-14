# Design: Robustezza errori del controller (nessuna KimaiError verso la UI)

**Data:** 2026-12-09
**Obiettivo:** Impedire che un errore API (`KimaiError` o una sua sottoclasse) sfugga dai metodi del controller chiamati dai callback Tk; in caso di errore la UI deve mostrare un messaggio leggibile e lo stato (timesheet/timer) deve restare coerente.

## Contesto

Il client è un'app Python/Tkinter con tre livelli:

```
UI (ui/) ──→ AppController (controller.py) ──→ KimaiClient (api/client.py)
```

`KimaiClient` traduce già ogni errore HTTP/rete in `KimaiError`, `KimaiAuthError`, `KimaiNetworkError` o `KimaiNotFoundError`. Il controller gestisce questi errori in `select_customer`, `select_project`, `load_customers` e `check_active_session`, ma **non in tutti i metodi chiamati dalla UI**. Quando un `KimaiError` sfugge a un callback Tk, l'utente non vede nulla di utile: l'eccezione finisce su stderr e la finestra resta nello stato precedente.

Baseline attuale: `268 passed` con `.venv\Scripts\python.exe -m pytest -q`.

## Problema

| ID | Punto | Comportamento attuale |
|---|---|---|
| P1 | `controller.start()` — `get_active_timesheet()` (circa `controller.py:394`) | La chiamata è fuori dal `try`: un errore di rete/auth sfugge a `toggle()` → `MainWindow._on_toggle()` → callback Tk. |
| P2 | `controller.stop()` — `except KimaiNetworkError` (circa `controller.py:426`) | Solo gli errori di rete sono gestiti; 401/403/404/500 sfuggono a `_on_toggle()` e a `exit_sequence()`. |
| P3 | `controller.create_project()` (circa `controller.py:449`) + `ProjectDialog._on_save()` (circa `project_dialog.py:112`) | Nessuno dei due gestisce `KimaiError`: il dialog resta aperto senza messaggio e l'eccezione sfugge al callback Tk. |
| P4 | `controller.notify()` (circa `controller.py:237`) | Un subscriber che solleva viene ignorato con `pass`: il bug sparisce senza traccia nel log. |

## Comportamento atteso (contratto)

1. **Nessuna `KimaiError` esce** da `start()`, `stop()`, `toggle()` o `create_project()` quando sono invocati da un callback Tk.
2. **Ogni errore gestito** passa da `_handle_kimai_error()`: scrive il dettaglio tecnico nel log, valorizza `last_error` con il messaggio italiano e chiama `notify()`.
3. **`start()` non avvia** se non riesce a leggere il timesheet attivo o se il `begin` non è parsabile: senza quella informazione non può verificare la sovrapposizione dei 15 minuti.
4. **`stop()` non azzera** `_timesheet_id`, `_started_at` o `_started_wall` quando il server non ha confermato la chiusura: il timer continua, come già avviene per gli errori di rete.
5. **`create_project()` restituisce `Project | None`**: `None` se la creazione fallisce; il progetto creato viene restituito anche se il successivo reload di `list_projects()` fallisce (evita duplicati al retry).
6. **La UI mostra `last_error`**:
   - `MainWindow._on_toggle()` lo mostra nel campo descrizione, nello stesso punto già usato per l'errore di sovrapposizione. Se il controller solleva `RuntimeError` (`err_active`, `err_overlap`) e `last_error` è vuoto, mostra `str(exc)`: oggi il messaggio di sovrapposizione non viene impostato in `last_error` e resterebbe invisibile;
   - `ProjectDialog._on_save()` lo mostra nel label del dialog e lascia il dialog aperto.
7. **`notify()` continua** a chiamare gli altri subscriber e logga l'eccezione del subscriber fallito.

## Decisioni di design

- **`_parse_begin(value) -> datetime | None`**: funzione a livello di modulo, usata da `check_active_session()` e `start()`. Accetta `%Y-%m-%d %H:%M:%S` e ISO 8601; normalizza un eventuale datetime aware a naive locale; restituisce `None` per valori mancanti o non parsabili. Questo elimina la duplicazione e impedisce che `KeyError`/`ValueError` sfuggano.
- **`start()`**: `try/except KimaiError` attorno a `get_active_timesheet()`; payload non-dict o `begin` assente → `_handle_kimai_error(KimaiError(t("err_response")), "start_timesheet")` e `return`.
- **`stop()`**: `except KimaiError as exc` → `_handle_kimai_error(exc, "stop_timesheet")`; nessun azzeramento dello stato.
- **`create_project()`**: due `try/except` separati (creazione e reload), così un reload fallito non fa credere che la creazione sia fallita.
- **`notify()`**: `log_exception(self._logger, exc, "subscriber")`.
- **Nessuna nuova chiave i18n**: si usano `err_response` e i messaggi già prodotti dal client.

## Non-obiettivi

- Non spostare le chiamate di rete fuori dal thread Tk (UI non bloccante): intervento separato.
- Non introdurre paginazione o ricerca negli elenchi.
- Non modificare `KimaiClient`, `endpoints.py`, `i18n.py`, `config.py` o `exit_handler.py`.
- Non cambiare il comportamento del tray o della chiusura applicazione.
- Non aggiungere dipendenze.

## Criteri di accettazione

| ID | Criterio |
|---|---|
| AC1 | `start()` con `get_active_timesheet()` che solleva `KimaiNetworkError` → nessuna chiamata `start_timesheet`, `is_running()` False, `last_error` non vuoto, nessuna eccezione. |
| AC2 | `start()` con payload attivo senza `begin` (o `begin` non parsabile) → nessun avvio, `last_error == t("err_response")`. |
| AC3 | `stop()` con `KimaiAuthError` o `KimaiError` → nessuna eccezione, `is_running()` True, `elapsed_seconds()` invariato, `last_error` non vuoto. |
| AC4 | `create_project()` con `KimaiError` → restituisce `None`, `last_error` non vuoto, nessuna eccezione. |
| AC5 | `create_project()` riuscito + `list_projects()` che fallisce → restituisce il `Project` creato, `last_error` non vuoto. |
| AC6 | `ProjectDialog` con `create_project()` → `None` → dialog ancora aperto e label con `last_error`. |
| AC7 | `MainWindow._on_toggle()` con `last_error` valorizzato dal controller → campo descrizione con il messaggio. Con `RuntimeError` e `last_error` vuoto → campo descrizione con `str(exc)` (es. `err_overlap`). |
| AC8 | `notify()` con un subscriber che solleva → gli altri subscriber vengono chiamati e l'errore è nel log. |
| AC9 | Suite completa verde: 268 test esistenti + nuovi test. |

## Verifica

- `.venv\Scripts\python.exe -m pytest -q` → tutti verdi.
- Test mirati: `tests/test_controller.py`, `tests/test_main_window.py`, `tests/test_settings_dialog.py`.
- Controllo manuale del diff: nessun `print`, nessun token nel log, messaggi in italiano.

## Rischi e rollback

- **Contratto `create_project`**: passa da `Project` a `Project | None`. Unico chiamante verificato: `ProjectDialog`.
- **`stop()` non propaga più**: nessun chiamante attende l'eccezione; `exit_sequence()` la catturava già.
- **`notify()` logga**: può aumentare il rumore se un subscriber ha un bug, ma è il comportamento desiderato.
- **Rollback**: un commit per task; `git revert` del commit interessato è sufficiente. Nessuna migrazione di dati.
