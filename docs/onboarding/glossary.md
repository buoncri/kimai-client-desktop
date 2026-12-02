# Glossario

Termini del dominio Kimai e del progetto Kemai, con il loro significato **esatto** nel codice.

## Tabella

| Termine | Significato | Dove |
|---------|-------------|------|
| **Kimai** | Software open-source di tracking del tempo (https://kimai.org). L'app Kemai è un client web per un'istanza Kimai 1.x. | `api/client.py` (docstring) |
| **timesheet** | Una sessione di lavoro registrata su Kimai. Ha un `id`, un `project`, un `activity`, un `begin` e un `end` opzionale. | `api/client.py:199` |
| **customer** | Il nodo più alto della gerarchia. Un cliente Kimai ha progetti e attività. | `models.py:13` |
| **project** | Un progetto, appartiene a un cliente (`customer_id`). | `models.py:25` |
| **activity** | Un'attività, appartiene a un progetto (`project_id`). | `models.py:36` |
| **selezione a cascata** | La UI mostra tre `Combobox` in ordine: Cliente → Progetto → Attività. Selezionare un cliente azzera le liste figlio; selezionare un progetto azzera l'attività. | `controller.py:125-147` |
| **timesheet attivo** | Un timesheet senza campo `end` nella risposta API. Rilevato da `get_active_timesheet()` (`api/client.py:265`). | `api/client.py:265` |
| **overlap 15 min** | Kimai arrotonda il `begin` per eccesso a blocchi di 15 minuti. Se l'arrotondamento è ≤ ora corrente, il nuovo timesheet si sovrapporrebbe. Blocca `start()` con `err_overlap`. | `controller.py:228`, `round_up_to_15min()` |
| **tray / vassoio** | Sistema tray (iconcina nella barra delle applicazioni). L'app può rimanere minimizzata qui. | `kemai_client/tray.py` |
| **token API** | Credenziale di autenticazione inviata in `X-AUTH-TOKEN`. Salvato in chiaro in `%APPDATA%\KimaiClient\config.json`. | `config.py:38`, `api/client.py:91` |
| **TLS / verify_tls** | Verifica del certificato TLS del server. `True` di default; `False` su scelta esplicita (server interno con certificato non fidato). | `api/client.py:81` |
| **config** | Oggetto `Config` (dataclass) che contiene `host`, `username`, `token`, `close_to_tray`, `last_customer_id`, `last_project_id`, `verify_tls`. Persistito su disco in modo atomico. | `config.py:22` |
| **wall_clock** | Funzione che restituisce l'orario da parete (`datetime.datetime.now`). Iniettata in `AppController.__init__()` per test deterministici. Usata per il campo `begin` inviato all'API e per la label "Avviato il". | `controller.py:56` |
| **`exit_sequence`** | Sequenza di chiusura: 1) `controller.stop()` se in corso, 2) `tray.stop()`, 3) `root.quit()`, 4) `root.destroy()`. Non interrompe per errori di rete. | `exit_handler.py:30` |
| **`_ready_controller`** | Fixture helper nei test: costruisce un `AppController` con `FakeClient` iniettato e clienti già caricati. | `tests/test_controller.py:58` |
| **`FakeClient`** | Client finto nei test: registra le chiamate e restituisce dati fissi. Non apre socket. | `tests/test_controller.py:20` |
| **`log_exception`** | Funzione che scrive stack trace completo sul file di log e RESTITUISCE il messaggio breve. Azzera `__cause__` e `__context__` per evitare che il token compaia nel log. | `logging_setup.py:63` |
| **`STRINGS`** | Dizionario in `i18n.py` con 31 chiavi. Tutte le stringhe visibili passano da `t(key, **kwargs)`. | `i18n.py:14` |
| **`t()`** | Funzione di formattazione: `t("status_connected", version="1.15")` → `"Connesso a Kimai 1.15"`. Solleva `KeyError` se la chiave manca. | `i18n.py:55` |
| **`START_TICK_DELAY_MS`** | Intervallo del cronometro: 1000 ms (1 secondo). | `constants.py:15` |
| **`DEFAULT_PAGE_SIZE`** | Dimensione massima degli elenchi API: 200. Se un elenco contiene esattamente 200 elementi, il server potrebbe averne altri (`last_list_truncated = True`). | `api/endpoints.py:37` |
| **`last_list_truncated`** | Flag booleano su `KimaiClient` che indica se l'ultima chiamata API ha restituito il massimo di elementi. La UI mostra un avviso arancione. | `api/client.py:83` |

## Gerarchia delle eccezioni

```
KimaiError (base: messaggio in italiano, .status)
├── KimaiAuthError        ← HTTP 401 o 403
├── KimaiNetworkError     ← OSError / timeout
└── KimaiNotFoundError    ← HTTP 404
```

Tutte ereditano da `Exception` e sono definite in `api/errors.py`.

## Gerarchia dei moduli

```
kemai_client/
├── api/
│   ├── client.py        ← unico modulo che parla con il server
│   ├── endpoints.py     ← percorsi API (verificati live 2026-10-08)
│   └── errors.py        ← gerarchia eccezioni
├── ui/
│   ├── main_window.py   ← finestra principale (282×312)
│   └── widgets.py       ← StopButton (ottagono), format_duration
├── config.py            ← persistenza Config su disco (atomico)
├── controller.py        ← AppController: unico detentore dello stato
├── i18n.py              ← dizionario STRINGS + t()
├── constants.py         ← numeri magici globali
├── exit_handler.py      ← exit_sequence
├── logging_setup.py     ← RotatingFileHandler + log_exception
├── models.py            ← Customer, Project, Activity
└── tray.py              ← tray icon
```

## Note sui dati

- **`display`**: proprietà su `Customer`, `Project`, `Activity` che restituisce il `name`. La UI legge sempre `display`, mai `name` direttamente (così un eventuale cambio di formato resta confinato in `models.py`).
- **`id` vs `ID`**: il server Kimai (basato su Symfony) usa capitalizzazione non uniforme. `_get_id()` (`api/client.py:50`) legge entrambi i campi.
- **Formato `begin`**: `"Y-m-d H:i:s"` (es. `"2026-10-16 08:30:00"`). Accettato anche ISO con `T`.
