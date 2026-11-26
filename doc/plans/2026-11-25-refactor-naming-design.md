# Design: Rifattorizzazione Naming/Identificativi (Revisione B)

**Data:** 2026-11-25
**Obiettivo:** Ridurre ridondanze, standardizzare pattern, migliorare leggibilità del codice
**Priorità:** B — Naming/identificativi

## Scopo

La revisione B si concentra su **coerenza e chiarezza** dei nomi in tutto il codice sorgente. L'obiettivo è rendere il codice "autodocumentante": leggendo il nome si capisce il ruolo.

## Attività

1. **Pattern ricorrenti**
   - `_private` vs `public`
   - `client/client` vs `client/client_instance`
   - `list`/`items` vs `list`/`list_items`
   - `state` vs `status`
   - `data` vs `payload`
   - `log` vs `logger`
   - `error` vs `exception`
   - `cfg` vs `config`
   - `main` vs `main_window`
   - `create`/`new` vs `make`/`build`
   - `get` vs `fetch` vs `retrieve`

2. **Conflitti di nomenclatura**
   - Stesso concetto con nomi diversi in file diversi
   - Es: `app_controller` in `app.py` vs `controller` in `controller.py`
   - Es: `kimai_client` vs `client`

3. **Convenzioni di tipi**
   - Classi: `CamelCase`
   - Funzioni/variabili: `snake_case`
   - Attributi privati: `_snake_case`
   - Costanti: `UPPER_SNAKE_CASE` (se presente)

4. **Ambiguità**
   - `update` che può aggiornare o sovrascrivere
   - `save` che può salvare o sovrascrivere/sincronizzare

## Metodologia

Approccio **incrementale a file**: per ogni modulo si analizzano tutti i nomi pubblici e interni, si raccolgono i problemi rilevati, si decide se è coerente con i pattern esistenti, e infine si propone una ristrutturazione.

Workflow per ogni file:
1. **Analisi**: leggo tutto il file, annoto nomi che violano pattern o creano ambiguità
2. **Catalogazione**: raggruppo i problemi in categorie (pattern, ambiguità, coerenza)
3. **Decisioni**: per ogni problema decido se cambiare il nome o lasciare invariato
4. **Ristrutturazione**: applico le modifiche

## File per ordine di priorità

**Priorità 1 — Core logic**: `controller.py`, `api/client.py`
**Priorità 2 — UI**: `main_window.py`, `settings_window.py`, `project_dialog.py`, `widgets.py`
**Priorità 3 — Composizione**: `app.py`, `tray.py`, `exit_handler.py`, `config.py`
**Priorità 4 — Helper**: `geometry.py`, `i18n.py`, `logging_setup.py`, `models.py`

## Riferimento pattern standard del repo

- Classi: `CamelCase` (es. `AppController`, `KimaiClient`, `Customer`, `Project`)
- Funzioni/variabili: `snake_case` (es. `load_customers`, `select_customer`, `check_active_session`)
- Attributi privati: `_snake_case` (es. `_clients`, `_config`, `_subscribers`)
- Costanti: `UPPER_SNAKE_CASE` (se presente)

## Non tocco

- Test (torneremo a C con pattern/abstraction anche su test)
- Docstring (già in italiano coerente)
- File esterni (`tools/`, `.gitignore`)

## Note

Questa revisione è parte di una serie di rifattorizzazioni:
- B (naming) — in corso
- C (pattern/abstraction) — futuro
- D (error handling) — futuro, se necessario
