# Mappa architettura — Kimai Desktop Client

## Moduli e responsabilità

| Modulo | Responsabilità |
|--------|---------------|
| `kemai_client/__main__.py` | Entry point: importa e chiama `app.main()`. |
| `kemai_client/app.py` | Composizione: carica config, costruisce controller, MainWindow, TrayIcon. Contiene `bootstrap_after_settings()`, `create_close_handler()` e `main()`. |
| `kemai_client/controller.py` | `AppController`: unico detentore dello stato. Coordina cascata (cliente → progetto → attività), cronometro, connect, load, start/stop timesheet. Notifica le finestre via `subscribe()`/`notify()`. |
| `kemai_client/api/client.py` | `KimaiClient`: client HTTP per l'API Kimai. Usa `requests.Session` (o un transport finto nei test). Metodi: `get_version`, `test_connection`, `list_customers`, `list_projects`, `list_activities`, `start_timesheet`, `stop_timesheet`, `create_project`, `get_active_timesheet`. |
| `kemai_client/api/endpoints.py` | Percorsi API: `VERSIONS`, `CUSTOMERS`, `PROJECTS`, `ACTIVITIES`, `TIMESHEETS` (tutti derivati da `BASE_PATH = "/api"`). Parametri: `PARAM_CUSTOMER`, `PARAM_PROJECT`, `PARAM_PAGE`, `PARAM_SIZE`. `DEFAULT_PAGE_SIZE = 200`. |
| `kemai_client/api/errors.py` | `KimaiError` (base), `KimaiAuthError`, `KimaiNetworkError`, `KimaiNotFoundError`. Messaggi in italiano, mai contenenti token. |
| `kemai_client/config.py` | `Config` (dataclass: host, username, token, close_to_tray, last_customer_id, last_project_id, verify_tls). `load()`, `save()` (atomica), `get_default_path()`, `is_configured()`. |
| `kemai_client/tray.py` | `TrayIcon`: icona nel vassoio con pystray. Funzioni pure: `close_behavior()`, `toggle_menu_label()`, `build_icon()`. Menu: Mostra, Avvia/Ferma, Esci. |
| `kemai_client/ui/main_window.py` | Finestra principale (282×312 px): cascata Cliente/Progetto/Attività, StopButton ottagono, cronometro, "Avviato il". |
| `kemai_client/ui/settings_window.py` | Finestra Impostazioni: host, username, token, checkbox close_to_tray, checkbox ignore_tls, Prove/Annulla/Salva. |
| `kemai_client/ui/project_dialog.py` | Dialog modale per creare un progetto: campo Nome, combobox Cliente. |
| `kemai_client/ui/widgets.py` | `StopButton` (Canvas con poligono ottagono), `format_duration()`, `draw_octagon()`. |
| `kemai_client/exit_handler.py` | `exit_sequence()`: unico percorso di chiusura (stop timesheet → stop tray → root.quit() → root.destroy()). |
| `kemai_client/logging_setup.py` | `setup_logging()`: RotatingFileHandler su `%APPDATA%\KimaiClient\kimai.log`, 512 KB, 3 backup. `log_exception()`: cancella la catena di eccezioni prima del log per proteggere il token. |
| `kemai_client/constants.py` | `DEFAULT_TIMEOUT=10.0`, `WINDOW_WIDTH=282`, `WINDOW_HEIGHT=312`, `START_TICK_DELAY_MS=1000`, `ICON_SIZE=64`. |
| `kemai_client/i18n.py` | `STRINGS` (dizionario italiano), `t(key, **kwargs)` — formatta stringhe. Tutte le stringhe visibili passano da qui. |
| `kemai_client/models.py` | `Customer`, `Project`, `Activity` (dataclass frozen). |
| `kemai_client/geometry.py` | `octagon_points()`: 8 vertici equidistanti a 45°, partenza a 22,5°. |

## Diagramma del flusso dati

```
┌─────────────────────────────────────────────────────────────────────┐
│ UI (Tkinter)                                                        │
│   MainWindow, SettingsWindow, ProjectDialog                         │
│   └─ legge: controller.customers, .is_running(), .elapsed_seconds() │
│   └─ notifica: controller.select_customer(id), controller.toggle()  │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│ AppController (kemai_client/controller.py)                          │
│   └─ subscribe(callback) → notify() invoca tutti i subscriber      │
│   └─ load_customers() → list_projects() → list_activities()        │
│   └─ start() → POST /api/timesheets                                 │
│   └─ stop() → PATCH /api/timesheets/{id}                            │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│ KimaiClient (kemai_client/api/client.py)                            │
│   └─ session.request(method, url, headers, params, json, timeout)  │
│   └─ _request() traduce in KimaiError / KimaiAuthError / ...       │
│   └─ transport iniettato (requests.Session o FakeTransport)         │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│ requests.Session → API Kimai (server remoto)                        │
│   Headers: X-AUTH-USER, X-AUTH-TOKEN, Accept: application/json     │
│   Path prefix: /api (da endpoints.py)                               │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
              return via notify() / callback (subscriber)
              ──────────────────────────────────────────
              MainWindow.refresh() → aggiona tutti i widget
```

## Regole architetturali

1. **La UI non chiama mai l'API direttamente.**
   Le finestre leggono solo gli attributi pubblici di `AppController` e lo
   notificano (`select_customer`, `toggle`, `set_description`). Il controller
   contatta il `KimaiClient`.

2. **Le stringhe visibili passano tutte da `i18n.t()`.**
   Nessun testo hardcoded nelle finestre. `kemai_client/ui/` importa solo
   `i18n.t()`, mai `KimaiClient`.

3. **I path API sono unici in `endpoints.py`.**
   Tutti i percorsi (`VERSIONS`, `CUSTOMERS`, `PROJECTS`, `ACTIVITIES`,
   `TIMESHEETS`) derivano da `BASE_PATH = "/api"`. Nessun path hardcoded
   altrove.

## Flusso di avvio

```
kemai_client/__main__.py
    │
    ▼
app.main()
    │
    ├── setup_logging()  →  %APPDATA%\KimaiClient\kimai.log (RotatingFileHandler)
    ├── config.load()   →  %APPDATA%\KimaiClient\config.json
    ├── AppController(config)
    │       └── apply_config()  (costruisce KimaiClient dalla config)
    │
    ├── is_configured(config)?
    │   ├── NO  →  SettingsWindow(root, controller, on_closed=...)
    │   │           root.after(200, settings._entry_host.focus_set)
    │   │           on_settings_closed(saved) → bootstrap_after_settings(saved)
    │   │               → "open" → MainWindow(...)
    │   │               → "quit" → exit_sequence()
    │   └── SI  →  MainWindow(root, controller, ...)
    │
    ├── TrayIcon(controller, root)
    │       └── start()  →  thread daemon, icon.run(setup)
    │
    └── root.protocol("WM_DELETE_WINDOW", create_close_handler(...))
            └── close_behavior(close_to_tray) → "withdraw" o "destroy"
```

## Flusso di chiusura

Tutte le uscite passano da `exit_sequence()` in `kemai_client/exit_handler.py`:

```
exit_sequence(controller, root, tray)
    │
    ├── (1) if controller.is_running(): controller.stop()
    │       └── cattura qualsiasi eccezione, non propaga
    │
    ├── (2) tray.stop()
    │       └── cattura qualsiasi eccezione, non propaga
    │
    ├── (3) root.quit()
    │
    └── (4) root.destroy()
```

Chiamato da: File → Esci, Modifica → Esci, menu del vassoio (Esci),
WM_DELETE_WINDOW (X della finestra).

## Threading

- **Tkinter gira nel main thread.** Ogni callback di Tkinter (`root.after`,
  binding di widget) vive nel main thread.

- **pystray gira in un thread daemon dedicato.**
  `TrayIcon.start()` crea un `threading.Thread(target=self._run, daemon=True)`.
  Il metodo `_run` chiama `self._icon.run(_setup)`.

  > ⚠️ **Nota importante:** il codice usa `icon.run(setup)`, **NON**
  > `run_detached()`. `run_detached()` aprirebbe un thread interno di pystray
  > che **non** è daemon, e il processo non morirebbe mai se il tray crashasse.
  > Il thread daemon creato manualmente è la rete di sicurezza: se il tray
  > crasha, il processo Python termina comunque.

- **Callback del menu pystray:** ogni callback passa da `root.after(0, fn)`
  prima di toccare qualsiasi widget Tkinter.

## Config e log

| Risorsa | Percorso reale | Rotazione |
|---------|---------------|-----------|
| Configurazione | `%APPDATA%\KimaiClient\config.json` | Scrittura atomica (`.tmp` + `os.replace()`) |
| Log | `%APPDATA%\KimaiClient\kimai.log` | `RotatingFileHandler`, 512 KB, 3 backup |

Il token **non compare mai nel log**: `log_exception()` azzera
`exc.__cause__` e `exc.__context__` prima di chiamare `logger.exception()`,
impedendo che un `HTTPError` sottostante (che contiene l'URL con il token)
venga stampato.

## Discrepanze con il README.md esistente

| Affermazione nel README | Comportamento reale (verificato nel codice) |
|------------------------|---------------------------------------------|
| *"pystray usa un thread daemon (run_detached())"* | Il codice usa `icon.run(setup)` in un thread **daemon** creato manualmente (`threading.Thread(daemon=True)`). `run_detached()` **non** viene usato. |
| *"Il file non è tracciato da git (.gitignore lo esclude)"* | Il `.gitignore` contiene solo `config.json` e `*.local.json` come pattern generici, non il percorso completo `%APPDATA%\KimaiClient\config.json`. |
| *"Le dipendenze runtime sono tre: requests, pystray (Pillow come dipendenza transitiva), pystray (per l'icona nel vassoio)"* | pystray è menzionato due volte (ridondante). Le dipendenze runtime sono `requests`, `pystray` (che dipende da Pillow). |
