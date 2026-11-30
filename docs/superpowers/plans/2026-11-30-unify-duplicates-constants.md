# Unificare duplicati e costanti — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rimuovere le varianti "solo test" di AppController, unificare il logging su `_handle_kimai_error`, centralizzare le costanti cross-modulo in `constants.py`, e rendere i test più leggibili tramite un helper di costruzione.

**Architecture:** Refactor puro (nessun cambio di comportamento). Si introduce un modulo `constants.py` senza dipendenze interne; si pubblicano `set_client` e si elimina `_load_customers`; si convertono le chiamate dirette a `log_exception` in `_handle_kimai_error`; i test usano un helper `_ready_controller`.

**Tech Stack:** Python 3.12, pytest, Tkinter (solo import, non eseguito nei test di controller).

**Spec:** `docs/superpowers/specs/2026-11-30-unify-duplicates-constants-design.md`

## Global Constraints

- Baseline test: `1 failed, 307 passed` (il fallimento resta `TestOverlap.test_start_fails_when_active_session_overlaps`); aggiornare il conteggio solo se il numero di test cambia.
- Test sempre con `.venv\Scripts\python.exe -m pytest`.
- `%APPDATA%` è isolato dalla fixture `isolated_appdata`; non scrivere config reali.
- Nessun messaggio utente o chiave i18n modificata.
- `DEFAULT_PAGE_SIZE` resta in `endpoints.py` (dominio API).

## Review Focus

- Un junior che legge `controller.py` deve capire in 30 secondi la differenza tra `connect()` e `set_client()`: il docstring deve essere esplicito.
- `load_customers()` deve continuare a gestire l'errore senza crashare anche quando il logger non ha handler (ambienti di test).
- Il helper `_ready_controller` non deve mascherare i test che verificano il flusso di connessione/config.
- Le costanti importate non devono creare import circolari.
- La doppia notifica in caso di errore in `select_customer`/`select_project` non deve rompere test che contano i subscriber.

---

### Task 1: Creare `kemai_client/constants.py`

**Files:**
- Create: `kemai_client/constants.py`
- Test: (smoke via Task 5)

- [ ] **Step 1: Scrivere il modulo**

Creare `kemai_client/constants.py` con esattamente:

```python
"""Costanti globali dell'applicazione.

Un unico posto dove cercare i numeri "magici" del progetto. I valori
specifici di un dominio (es. DEFAULT_PAGE_SIZE) restano nel modulo
che li possiede (endpoints.py), perché dipendono dalla verifica live
contro il server Kimai.
"""

# --- API ---
DEFAULT_TIMEOUT: float = 10.0

# --- UI ---
WINDOW_WIDTH: int = 282
WINDOW_HEIGHT: int = 312
START_TICK_DELAY_MS: int = 1000

# --- Tray ---
ICON_SIZE: int = 64
```

- [ ] **Step 2: Commit**

```bash
git add kemai_client/constants.py
git commit -m "feat: aggiungi constants.py per costanti globali"
```

---

### Task 2: Usare le costanti in `client.py`, `main_window.py`, `tray.py`

**Files:**
- Modify: `kemai_client/api/client.py` (riga 27 `DEFAULT_TIMEOUT = 10.0` e import)
- Modify: `kemai_client/ui/main_window.py` (righe 20-23 costanti locali)
- Modify: `kemai_client/tray.py` (riga 31 `ICON_SIZE = 64`)

**Interfaces:**
- Consumes: `kemai_client.constants.DEFAULT_TIMEOUT`, `WINDOW_WIDTH`, `WINDOW_HEIGHT`, `START_TICK_DELAY_MS`, `ICON_SIZE`
- Produces: nessuna nuova API pubblica; i nomi dei simboli restano gli stessi nei moduli consumatori.

- [ ] **Step 1: Aggiornare `client.py`**

In `kemai_client/api/client.py`, sostituire:

```python
DEFAULT_TIMEOUT = 10.0
```

con l'import (dopo gli import esistenti del modulo, prima della classe `Response`):

```python
from kemai_client.constants import DEFAULT_TIMEOUT
```

Il resto del file usa `DEFAULT_TIMEOUT` invariato (costruttore `KimaiClient`).

- [ ] **Step 2: Aggiornare `main_window.py`**

In `kemai_client/ui/main_window.py`, sostituire il blocco:

```python
# Dimensioni della finestra.
_WIDTH = 282
_HEIGHT = 312
_START_TICK_DELAY_MS = 1000
```

con:

```python
from kemai_client.constants import (
    WINDOW_WIDTH as _WIDTH,
    WINDOW_HEIGHT as _HEIGHT,
    START_TICK_DELAY_MS as _START_TICK_DELAY_MS,
)
```

Mantenere gli alias `_WIDTH`/`_HEIGHT`/`_START_TICK_DELAY_MS` per non toccare il resto del file (usa `_WIDTH`, `_HEIGHT`, `_START_TICK_DELAY_MS`).

- [ ] **Step 3: Aggiornare `tray.py`**

In `kemai_client/tray.py`, sostituire:

```python
# Dimensione icona del vassoio (quadrato).
ICON_SIZE = 64
```

con:

```python
from kemai_client.constants import ICON_SIZE
```

- [ ] **Step 4: Smoke test import**

Run: `.\.venv\Scripts\python.exe -c "import kemai_client.api.client, kemai_client.ui.main_window, kemai_client.tray; print('ok')"`
Expected: `ok`

- [ ] **Step 5: Commit**

```bash
git add kemai_client/api/client.py kemai_client/ui/main_window.py kemai_client/tray.py
git commit -m "refactor: usa constants.py per timeout, dimensioni, icon size"
```

---

### Task 3: Refactor `controller.py` (rimozione duplicati + logging unificato)

**Files:**
- Modify: `kemai_client/controller.py`

**Interfaces:**
- Produces: `AppController.set_client(client: KimaiClient) -> None` (pubblico, sostituisce `_connect`).
- Rimuove: `AppController._connect`, `AppController._load_customers`.
- Invariato: `AppController.connect`, `AppController.load_customers`, `_handle_kimai_error`.

- [ ] **Step 1: Sostituire `_connect` con `set_client`**

In `kemai_client/controller.py`, sostituire:

```python
    def _connect(self, client: KimaiClient) -> None:
        """Versione test: inietta un client finto direttamente."""
        self._client = client
```

con:

```python
    def set_client(self, client: KimaiClient) -> None:
        """Inietta un client già configurato.

        A differenza di `connect()`, non chiama l'API: assume che il client
        sia già pronto. In produzione è usato da `apply_config()`; nei test
        permette di iniettare un FakeClient senza toccare la rete.
        """
        self._client = client
```

- [ ] **Step 2: Rimuovere `_load_customers`**

Eliminare il metodo:

```python
    def _load_customers(self) -> List[Customer]:
        """Versione test: caricamento senza logger (evita setup_logging)."""
        try:
            self._customers = self._client.list_customers()
            self._truncated = self._client.last_list_truncated
            self.notify()
        except KimaiError:
            self._customers = []
            self._truncated = False
        return self._customers
```

Verificare che `load_customers()` sia l'unica implementazione e usi `_handle_kimai_error`:

```python
    def load_customers(self) -> List[Customer]:
        """Carica la lista clienti dall'API.

        Imposta self.customers e self.truncated.
        """
        try:
            self._customers = self._client.list_customers()
            self._truncated = self._client.last_list_truncated
            self.notify()
        except KimaiError as exc:
            self._handle_kimai_error(exc, "load_customers")
            self._customers = []
            self._truncated = False
        return self._customers
```

- [ ] **Step 3: Unificare logging in `check_active_session`**

Sostituire:

```python
        except KimaiError as exc:
            log_exception(self._logger, exc, "check_active_session")
            return False
```

con:

```python
        except KimaiError as exc:
            self._handle_kimai_error(exc, "check_active_session")
            return False
```

- [ ] **Step 4: Unificare logging in `select_customer`**

Sostituire:

```python
        except KimaiError as exc:
            log_exception(self._logger, exc, "select_customer")
```

con:

```python
        except KimaiError as exc:
            self._handle_kimai_error(exc, "select_customer")
```

- [ ] **Step 5: Unificare logging in `select_project`**

Sostituire:

```python
        except KimaiError as exc:
            log_exception(self._logger, exc, "select_project")
```

con:

```python
        except KimaiError as exc:
            self._handle_kimai_error(exc, "select_project")
```

- [ ] **Step 6: Verificare import `log_exception`**

L'import `from kemai_client.logging_setup import log_exception` resta (usato in `_handle_kimai_error`). Non rimuoverlo.

- [ ] **Step 7: Commit**

```bash
git add kemai_client/controller.py
git commit -m "refactor: rimuovi duplicati controller e unifica logging"
```

Nota: a questo punto i test che usano `_connect`/`_load_customers` falliscono; si correggono al Task 4.

---

### Task 4: Aggiornare `tests/test_controller.py`

**Files:**
- Modify: `tests/test_controller.py`

**Interfaces:**
- Consumes: `AppController.set_client`, `AppController.load_customers`, helper `_ready_controller(ctrl, client)`.

- [ ] **Step 1: Aggiungere helper `_ready_controller`**

Dopo la definizione di `FakeClient` (prima di `TestSelectCascade`), aggiungere:

```python
def _ready_controller(client=None, **kwargs):
    """Costruisce un AppController con client iniettato e clienti caricati.

    Riduce la ripetizione delle 4 righe di setup presenti in molti test.
    Non usare per i test che verificano il flusso di connessione/config.
    """
    if client is None:
        client = FakeClient()
    ctrl = AppController(lambda h, u, t: client, **kwargs)
    ctrl.set_client(client)
    ctrl.load_customers()
    return ctrl, client
```

- [ ] **Step 2: Sostituire i blocchi di setup ripetuti**

Nei test che seguono il pattern:

```python
    client = FakeClient()
    ctrl = AppController(lambda h, u, t: client)
    ctrl._connect(client)
    ctrl._load_customers()
```

sostituire con:

```python
    ctrl, client = _ready_controller()
```

Applicare la sostituzione meccanica dove il blocco è identico (senza `clock=...` o altri kwargs). Per i test con `clock=...` o `config=...`, mantenere il setup esplicito ma rinominare `_connect`→`set_client` e `_load_customers`→`load_customers`.

- [ ] **Step 3: Rinominare occorrenze rimanenti**

Sostituire in tutto il file:
- `ctrl._connect(` → `ctrl.set_client(`
- `ctrl._load_customers()` → `ctrl.load_customers()`

- [ ] **Step 4: Verificare che non restino riferimenti ai vecchi nomi**

Run: `.\.venv\Scripts\python.exe -c "import re, pathlib; p=pathlib.Path('tests/test_controller.py'); s=p.read_text(); print('_connect' in s, '_load_customers' in s)"` (escludendo il commento del helper se presente)
Expected: `False False` (o solo in commenti).

- [ ] **Step 5: Eseguire i test del controller**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: tutti passano tranne `TestOverlap.test_start_fails_when_active_session_overlaps`.

- [ ] **Step 6: Commit**

```bash
git add tests/test_controller.py
git commit -m "test: aggiorna controller test a set_client/load_customers e helper"
```

---

### Task 5: Verifica finale

**Files:** nessuno (solo verifica)

- [ ] **Step 1: Suite completa**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: `1 failed, 307 passed` (il fallimento resta l'overlap noto).

- [ ] **Step 2: Assenza di vecchi nomi nel progetto**

Run (PowerShell):
```powershell
Get-ChildItem -Recurse -File -Include *.py | Where-Object { $_.FullName -notmatch '\\\.venv\\' } | Select-String -Pattern "_connect\b|_load_customers" | Select-Object -ExpandProperty Path | Sort-Object -Unique
```
Expected: nessun output (o solo commenti documentati).

- [ ] **Step 3: Smoke import**

Run: `.\.venv\Scripts\python.exe -c "import kemai_client.constants, kemai_client.controller, kemai_client.api.client, kemai_client.ui.main_window, kemai_client.tray; print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit di verifica (se necessario)**

Se tutto è già committato, nessun commit aggiuntivo. Altrimenti:
```bash
git add -A
git commit -m "chore: verifica finale unificazione duplicati e costanti"
```

---

## Note per gli agenti locali

- Non modificare il bug `_overlaps_15min` in questo intervento.
- Non rimuovere codice morto/generico (geometry helpers, tools) in questo intervento.
- Se un test fallisce per un motivo diverso dall'overlap noto, fermarsi e segnalare.
- Ogni task deve lasciare la suite verde (tranne il fallimento overlap noto).