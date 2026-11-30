# Design: Unificare duplicati e costanti (Intervento 1/3)

**Data:** 2026-11-30
**Obiettivo:** Rendere il codice autoesplicativo e meno duplicato, per essere comprensibile anche a un dev junior.
**Priorità:** Primo di tre interventi (seguiti da "rimozione codice morto/generico" e "fix _overlaps_15min").

## 1. Contesto

La codebase `kemai_client` è ben documentata (docstring in italiano) ma contiene duplicazioni che confondono:

- `AppController.connect()` (pubblico, chiama l'API) e `_connect()` (privato, inietta un client finto per i test) hanno nomi quasi identici ma ruoli opposti.
- `AppController.load_customers()` (con logging) e `_load_customers()` (senza logging, "versione test") sono quasi identici.
- Il logging in `controller.py` alterna `log_exception(self._logger, ...)` diretto e `self._handle_kimai_error(...)` senza una regola chiara.
- Costanti magiche sparse: `_WIDTH=282`, `_HEIGHT=312`, `_START_TICK_DELAY_MS=1000` in `main_window.py`; `DEFAULT_TIMEOUT=10.0` in `client.py`; `ICON_SIZE=64` in `tray.py`.

Questo intervento **non** cambia il comportamento osservabile. Il test `TestOverlap.test_start_fails_when_active_session_overlaps` resta il solo fallimento noto (intervento separato).

## 2. Obiettivi

- Eliminare le varianti "solo test" (`_connect`, `_load_customers`) a favore di metodi pubblici con nomi che esprimono l'intento.
- Standardizzare il logging su un unico punto (`_handle_kimai_error`).
- Centralizzare le costanti cross-modulo in `kemai_client/constants.py`.
- Ridurre la ripetizione nei test tramite un helper di costruzione del controller pronto.
- Mantenere verdi tutti i test tranne il fallimento overlap già noto.

## 3. Non-obiettivi

- Non si tocca il bug `_overlaps_15min` (intervento 3).
- Non si rimuove il codice morto/generico (`geometry.py` helper, script tools) (intervento 2).
- Non si cambia l'architettura (controller/UI/API restano come sono).
- Non si modificano i messaggi utente né le chiavi i18n.

## 4. Design

### 4.1 Controller — rimozione duplicati

In `kemai_client/controller.py`:

1. Rimuovere `_connect(self, client)`. Aggiungere metodo pubblico:

   ```python
   def set_client(self, client: KimaiClient) -> None:
       """Inietta un client (usato nei test e nei casi di composizione).

       A differenza di `connect()`, non chiama l'API: assume che il client
       sia già configurato e pronto. In produzione è usato solo da
       `apply_config()`; nei test permette di iniettare un FakeClient.
       """
       self._client = client
   ```

2. Rimuovere `_load_customers()`. Mantenere `load_customers()` come unica implementazione. Assicurarsi che, in caso di errore, usi `self._handle_kimai_error(exc, "load_customers")` (che imposta `last_error`, logga e notifica) e poi imposti `_customers = []`, `_truncated = False`.

3. Convertire le chiamate dirette a `log_exception(self._logger, exc, ...)` in:
   - `check_active_session`: `self._handle_kimai_error(exc, "check_active_session")` (poi `return False`).
   - `select_customer`: `self._handle_kimai_error(exc, "select_customer")`.
   - `select_project`: `self._handle_kimai_error(exc, "select_project")`.

   Nota: `_handle_kimai_error` chiama `notify()` internamente. I metodi `select_customer`/`select_project` chiamano comunque `notify()` alla fine (percorso di successo e di errore): una doppia notifica in caso di errore è accettabile e non cambia il comportamento osservabile. Per evitare confusione, si mantiene il `notify()` finale esplicito (documentato in docstring).

4. Rimuovere l'import `from kemai_client.logging_setup import log_exception` **solo se** non è più usato altrove in `controller.py`. Verificare: dopo la conversione, `log_exception` è usato solo dentro `_handle_kimai_error`. L'import rimane quindi necessario.

### 4.2 Costanti — nuovo modulo

Creare `kemai_client/constants.py`:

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

Aggiornare gli import:

- `kemai_client/api/client.py`: `from kemai_client.constants import DEFAULT_TIMEOUT` (rimuovere la definizione locale `DEFAULT_TIMEOUT = 10.0`).
- `kemai_client/ui/main_window.py`: sostituire `_WIDTH`, `_HEIGHT`, `_START_TICK_DELAY_MS` con import da `constants`. Rimuovere le definizioni locali.
- `kemai_client/tray.py`: `from kemai_client.constants import ICON_SIZE` (rimuovere `ICON_SIZE = 64` locale).

`DEFAULT_PAGE_SIZE` resta in `kemai_client/api/endpoints.py` (verificato live, dominio API).

### 4.3 Test — helper di costruzione

In `tests/test_controller.py` introdurre un helper a livello di modulo:

```python
def _ready_controller(client=None, **kwargs):
    """Costruisce un AppController con client iniettato e clienti caricati.

    Riduce la ripetizione delle 4 righe di setup che compaiono in ~40 test.
    """
    if client is None:
        client = FakeClient()
    ctrl = AppController(lambda h, u, t: client, **kwargs)
    ctrl.set_client(client)
    ctrl.load_customers()
    return ctrl, client
```

Sostituire, dove possibile, il blocco:

```python
client = FakeClient()
ctrl = AppController(lambda h, u, t: client)
ctrl._connect(client)
ctrl._load_customers()
```

con:

```python
ctrl, client = _ready_controller()
```

Mantenere il blocco esplicito nei test che verificano comportamenti di connessione/config (es. `TestConnectVerifyTls`, `TestClientLifecycle`), dove l'iniezione manuale è parte del test.

Rinominare meccanicamente tutte le occorrenze rimanenti `_connect(` → `set_client(` e `_load_customers()` → `load_customers()`.

### 4.4 File toccati

- `kemai_client/constants.py` (nuovo)
- `kemai_client/controller.py`
- `kemai_client/api/client.py`
- `kemai_client/ui/main_window.py`
- `kemai_client/tray.py`
- `tests/test_controller.py`

## 5. Rischi e mitigazioni

- **Doppia notifica in caso di errore** in `select_customer`/`select_project`: accettabile, non cambia assert. Se un test contasse le notifiche, aggiornarlo.
- **`load_customers()` ora logga anche nei test**: `log_exception` richiede un logger con handler. Nei test l'`isolated_appdata` fixture imposta `%APPDATA%`, ma `setup_logging()` potrebbe non essere stato chiamato. Verificare che `log_exception` non crashi senza handler (ciclo `for h in logger.handlers` vuoto → ok). I test `TestErrorsGoThroughLog` usano `caplog` e dovrebbero continuare a passare.
- **Import circolari**: `constants.py` non importa nulla dal progetto → nessun rischio.

## 6. Verifica

- `.\.venv\Scripts\python.exe -m pytest -q` → atteso `1 failed, 307 passed` (il fallimento resta `TestOverlap.test_start_fails_when_active_session_overlaps`).
- `grep` (PowerShell: `Select-String`) per `_connect`/`_load_customers` in `kemai_client/` e `tests/` deve restituire solo occorrenze in `.venv` (nessuna nel progetto).
- Import smoke: `python -c "import kemai_client.constants, kemai_client.controller, kemai_client.api.client, kemai_client.ui.main_window, kemai_client.tray"`.

## 7. Ordine di esecuzione suggerito (per agenti locali)

1. Creare `constants.py`.
2. Aggiornare import in `client.py`, `main_window.py`, `tray.py`.
3. Modificare `controller.py` (rimozione duplicati + logging).
4. Aggiornare `tests/test_controller.py` (helper + rinomina).
5. Eseguire i test e correggere eventuali regressioni.

Ogni step deve lasciare la suite verde (tranne il fallimento overlap noto).