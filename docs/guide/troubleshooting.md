# Risoluzione dei problemi

> Se il problema non è coperto qui, consulta il log in `%APPDATA%\KimaiClient\kimai.log`
> (definito in `kemai_client/logging_setup.py` con `RotatingFileHandler`).

---

## 1. Rete non raggiungibile (`err_network`)

- **Sintomo:** messaggio *"Rete non disponibile"* (`err_network`, defin. in `kemai_client/i18n.py`)
  nelle Impostazioni o nel campo Descrizione.
- **Causa:** server offline, DNS non risolto, firewall o rete diversa.
- **Strumento:** `tools/probe_api.py` — script di probing degli endpoint Kimai.
  Esegue combinazioni di autenticazione (X-AUTH-USER, Basic) e formato (JSON)
  contro `/api/version` e stampa un rapporto a console.
  ```
  .venv\Scripts\python.exe tools/probe_api.py https://host luca
  ```
  Usa `urllib.request` e `urllib.error.HTTPError`/`URLError` (def. in `tools/probe_api.py`).

---

## 2. Autenticazione non valida (`err_auth`)

- **Sintomo:** *"Autenticazione non valida. Verifica host e token."*
  (`err_auth`, defin. in `kemai_client/i18n.py`).
- **Causa:** token scaduto, revocato o errato; nome utente sbagliato.
- **Azione:** rigenera il token nel pannello Web di Kimai
  (Impostazioni utente → Token API → Genera nuovo token) e reinseriscilo
  nelle Impostazioni. Il token è memorizzato in chiaro su disco
  (`%APPDATA%\KimaiClient\config.json`, defin. in `kemai_client/config.py`).

---

## 3. Cronometro non si azzera dopo Ferma

- **Sintomo:** il timer continua a girare anche dopo aver premuto **Ferma**.
- **Causa:** la chiusura del timesheet non è stata confermata dal server
  (rete, auth, 4xx/5xx). La logica è in `controller.py`, metodo `stop()`:
  se `stop_timesheet()` solleva `KimaiError`, il controller mantiene lo
  stato invariato e il cronometro continua.
- **Azione:** verifica la connessione, poi ripeti **Ferma**.
  Se il server conferma, `_started_at` viene resettato a `0.0`
  e il contatore si azzera.

---

## 4. Finestra non si apre / configurazione corrotta

- **Sintomo:** l'app si avvia ma non mostra la finestra, o crasha all'avvio.
- **Causa:** il file `%APPDATA%\KimaiClient\config.json`
  (def. in `kemai_client/config.py`, `get_default_path()`) contiene JSON
  non valido o campi di tipo incompatibile.
- **Azione:** rinomina il file in `config.json.bak` (così l'app ricrea
  una configurazione vuota al prossimo avvio). La scrittura è atomica
  (`os.replace` su `.tmp`) e la lettura in `load()` gestisce silenziosamente
  i campi sconosciuti o di tipo errato.

---

## 5. Leggere il log

- **Percorso:** `%APPDATA%\KimaiClient\kimai.log`
  (def. in `kemai_client/logging_setup.py`, `get_default_log_path()`).
- **Rotazione:** 512 KB, 3 backup (`RotatingFileHandler`).
- **Formato:** `%(asctime)s %(levelname)s %(name)s: %(message)s`.
- **Nota:** il token è rimosso dalla catena di eccezioni prima del log
  (log_exception azzera `__cause__` e `__context__`).
