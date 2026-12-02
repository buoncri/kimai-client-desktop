# Convenzioni di codice

Regole di stile e architettura del progetto Kemai. Ogni regola è verificata contro il codice effettivo del repository.

## 1. Naming

| Concetto | Regola | Esempio nel repo |
|----------|--------|-----------------|
| Classi | `CamelCase` | `AppController` (`controller.py:45`), `MainWindow` (`ui/main_window.py:25`), `KimaiError` (`api/errors.py:9`) |
| Funzioni / variabili | `snake_case` | `select_customer()` (`controller.py:125`), `last_list_truncated` (`api/client.py:83`) |
| Attributi privati | `_snake_case` | `_customers`, `_handle_kimai_error()`, `_on_toggle()` |
| Costanti globali | `UPPER_SNAKE_CASE` | `WINDOW_WIDTH` (`constants.py:12`), `DEFAULT_TIMEOUT` (`constants.py:10`) |
| Getter / factory | `get_` o `load_` | `get_default_path()` (`config.py:52`), `get_default_log_path()` (`logging_setup.py:27`), `load_customers()` (`controller.py:118`) |
| Handler eventi | `_handle_*` | `_handle_click()` (`ui/widgets.py:73`), `_handle_kimai_error()` (`controller.py:246`) |
| Costanti di dominio | nel modulo che le possiede | `DEFAULT_PAGE_SIZE = 200` in `api/endpoints.py:37` (non in `constants.py`) |

> **Nota:** `constants.py` contiene SOLO i numeri magici globali (timeout, dimensioni finestra, icone). Le costanti di un dominio specifico (es. `DEFAULT_PAGE_SIZE`, `BASE_PATH`) restano in `api/endpoints.py`.

## 2. Errori

### Gerarchia delle eccezioni

Tutte le eccezioni del dominio ereditano da `KimaiError` (`api/errors.py:9`):

```
KimaiError          ← base, messaggio in italiano, contiene .status
├── KimaiAuthError  ← 401/403
├── KimaiNetworkError ← OSError / timeout
└── KimaiNotFoundError ← 404
```

### Regole di reporting

1. **Nessun gestore di errore usa mai `KimaiError` direttamente.** Tutti gli errori del client passano da `_handle_kimai_error()` (`controller.py:246`), che:
   - chiama `log_exception()` (`logging_setup.py:63`) per scrivere lo stack trace sul file di log;
   - assegna `str(exc)` a `self._last_error_msg` (messaggio breve italiano per la UI);
   - chiama `self.notify()` per aggiornare le finestre.

2. **Il token non finisce mai nei log.** `log_exception()` azzera `exc.__cause__` e `exc.__context__` prima di scrivere (`logging_setup.py:82-83`), impedendo che un `HTTPError` sottostante con l'URL completo (che include il token) compaia nello stack.

3. **I messaggi delle eccezioni sono in italiano.** `api/errors.py` contiene solo stringhe leggibili da un utente non tecnico. Lo status HTTP è disponibile su `.status` ma non viene stampato a schermo.

## 3. Stringhe e internazionalizzazione

- **Mai hardcoded nella UI.** Tutte le stringhe visibili passano da `i18n.t()` (`i18n.py:55`), che formatta `STRINGS[key]` con `**kwargs`.
- **La chiave è un contratto.** `tests/test_i18n.py` contiene una classe `TestKeys` che:
  - verifica che esistano esattamente le 31 chiavi richieste;
  - verifica che non ci siano chiavi extra non usate;
  - verifica che ogni valore sia di tipo `str`.
- **Aggiungere una chiave richiede di aggiornare `tests/test_i18n.py`** in modo atomico (stesso commit), altrimenti il test `test_no_extra_keys` fallisce.

## 4. Test

### Struttura

- **Framework:** pytest (`tests/`, `conftest.py`).
- **Fixture condivisa:** `tk_root()` in `conftest.py:45` — un singolo `tk.Tk()` con `scope="session"` condiviso da tutti i test che ne hanno bisogno. Il motivo: su Windows il ricaricamento di `init.tcl` dopo la distruzione di una root precedente è intermittente.
- **Fixture isolata:** `isolated_appdata()` in `conftest.py:28` — sposta `%APPDATA%` in una cartella temporanea per tutta la sessione, evitando che i test scrivano la configurazione reale dell'utente.

### Test del controller

- **Nessuna rete reale.** Si usa `FakeClient` (`tests/test_controller.py:20`) con dati fissi.
- **Clock iniettabile.** `wall_clock` (orologio da parete) e `clock` (monotonic per il cronometro) sono parametri di `AppController.__init__()` (`controller.py:55-56`). I test li iniettano con lambda deterministiche.
- **Nessun test dipende dall'ora reale.** Ogni test che verifica il cronometro usa `wall_clock=lambda: fixed_datetime` o `clock=lambda: valore_fisso`.

### Fixture helper

`_ready_controller()` in `conftest.py` (usato nei test) costruisce un controller con client iniettato e clienti già caricati, riducendo la ripetizione delle 4 righe di setup.

## 5. Costanti

- **Globali / numeri magici:** `constants.py` (`DEFAULT_TIMEOUT`, `WINDOW_WIDTH`, `WINDOW_HEIGHT`, `START_TICK_DELAY_MS`, `ICON_SIZE`).
- **Di dominio:** `api/endpoints.py` (`BASE_PATH`, `DEFAULT_PAGE_SIZE`, costanti di query). Derivano da una verifica live contro il server Kimai (2026-10-08).
- **Non aggiungere mai hardcoded path o timeout** nel controller o nelle finestre.

## 6. Architettura

```
Finestre (ui/) ──→ AppController (controller.py) ──→ KimaiClient (api/client.py)
                      ↑                                  ↑
                  notify()                           _request()
                      ↑                                  ↑
                  i18n.t()                         api/errors.py
```

- Le finestre **non chiamano mai l'API**. Leggono solo gli attributi pubblici del controller e lo notificano con `subscribe()`.
- Il controller **è l'unico detentore dello stato**. La UI è pura lettura + notifica.
- `i18n.py` non importa Tkinter, quindi è usabile nei test del controller.

## 7. Git e commit

- **Formato messaggi:** `tipo(area): descrizione` (es. `feat(ui): aggiungi bottone stop`, `fix(controller): allinea cascata su check_active_session`).
- **Un commit per task.** I commit sono atomici rispetto a un'unità logica di lavoro.
- **Niente file di log nel repo.** Il log vive in `%APPDATA%\KimaiClient\kimai.log` (`logging_setup.py:30`) e non è tracciato da git.

## 8. Convenzioni di scrittura

- **Docstring in italiano**, come nel codice esistente.
- **Nessun commento inline** che spieghi *cosa* fa il codice (il nome della funzione lo dice già).
- **Nessun `# type: ignore`** — i tipi sono dichiarati esplicitamente con `from __future__ import annotations`.
- **Nessun `print()`** in produzione. Tutto il logging passa da `logging.getLogger("kimai")`.
