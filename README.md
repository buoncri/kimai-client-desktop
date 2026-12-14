# Kimai Desktop Client (fork)

Client desktop in Python/Tkinter per l'API del server **Kimai** (time tracking - testato su server ver. 1.15 [antico]).

## Origine

Questo progetto è nato come **fork / alternativa** al client ufficiale [KEMAI](https://www.kimai.org/en/store/alexandreptj-kemai-desktop-client.html) di Alexandre Petitjean (AlexandrePTJ), disponibile sul marketplace di Kimai.

Le schermate nella cartella `img-ref/` sono screenshot del client KEMAI ufficiale — **non sono opera nostra**. L'autore delle schermate è Alexandre Petitjean; l'origine delle immagini è https://www.kimai.org/en/store/alexandreptj-kemai-desktop-client.html.

I file `.webp` sono gli originali scaricati dal sito di Kimai. I `.png` sono conversioni lossless prodotte con ffmpeg per poterli ispezionare più comodamente; i pixel sono identici.

Questo repository **non contiene asset grafici dell'applicazione**: il nostro client genera la propria icona a runtime con Pillow, senza file binari.

**License:** (Leggi in fondo).

## Nota

Questo codice è il **risultato di un test**: ho fatto girare un modello IA locale
su un PC non molto performante per verificare se una macchina modesta è in
grado di generare codice funzionante per un'app GUI desktop. Il risultato
tanto è qui.

## Installazione

### Prerequisiti

- **Python 3.10+** (3.12 consigliato)
- Windows (sviluppato e testato su Windows 10/11)

### Procedura

```bash
# Crea un ambiente virtuale
python -m venv .venv

# Attiva e installa le dipendenze
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Le dipendenze runtime sono **tre**: `requests`, `pystray` (Pillow come dipendenza transitiva), `pystray` (per l'icona nel vassoio).

### Esecuzione

```bash
.venv\Scripts\python.exe -m kemai_client
```

Al primo avvio appare la finestra **Impostazioni**: inserisci host, nome utente e token API.
Il pulsante "Salva" persiste la configurazione in `%APPDATA%\KimaiClient\config.json` (scrittura atomica).

## Configurazione

Il file di configurazione si trova in:

```
%APPDATA%\KimaiClient\config.json
```

Contiene:
| Campo | Descrizione |
|---|---|
| `host` | URL del server Kimai (es. `https://crono.bonificaumbra.local`) |
| `username` | Nome utente API |
| `token` | Token API (in chiaro, come deciso da Kimai) |
| `close_to_tray` | Chiudi nel vassoio di sistema |
| `last_customer_id` | Ultimo cliente selezionato |
| `last_project_id` | Ultimo progetto selezionato |
| `verify_tls` | Verifica del certificato TLS (`true` di default; `false` solo se il server interno usa un certificato non fidato — casella "Ignora la verifica del certificato TLS" nelle Impostazioni) |

Il file **non è tracciato da git** (`.gitignore` lo esclude).

## Token API

Il token è un dato sensibile: **non è mai stato inserito manualmente** nei file del repository e non compare in nessuna documentazione. Per generarlo:

1. Accedi al pannello Web di Kimai con le tue credenziali.
2. Vai su **Impostazioni utente** → **Token API** (o "Access tokens").
3. Clicca **Genera nuovo token** (dai un nome identificativo, es. "Desktop").
4. **Copia subito il token** (non sarà più visibile dopo la chiusura del dialog).
5. Incollalo nella finestra *Impostazioni* del client desktop.

> ⚠️ Il token è memorizzato in chiaro su disco (scelta deliberata: su Windows DPAPI
> richiederebbe un pacchetto aggiuntivo). Il file è sotto `%APPDATA%`, che
> è già per utente, e non viene tracciato da git.

## Interfaccia

La finestra principale (282×312 px) contiene:

- **Selettori a cascata**: Cliente → Progetto → Attività
- **Pulsante centrale a forma di ottagono**: alterna *Avvia* / *Ferma*
- **Cronometro** HH:MM:SS con aggiornamento ogni secondo
- **Campo "Avviato il"** con data/ora in sola lettura
- **Avviso di troncatura** (se l'elenco clienti/progetti/attività supera 200 elementi)

Il pulsante nel **vassoio di sistema** (pystray) mostra: *Mostra*, *Avvia/Ferma*, *Esci*.

## Strumenti

### `tools/probe_api.py` — Probing degli endpoint Kimai

Script per verificare le varianti di autenticazione (X-AUTH-USER vs Basic) e
i formati di output su un'istanza Kimai reale. Gira su una macchina connessa
alla rete interna.

```bash
.venv\Scripts\python.exe tools/probe_api.py https://<host> <username>
# poi incolla il token quando richiesto.
```

Non richiede token nel sorgente: li chiede in input da `getpass`.

### `tools/verify_fix.py` — Verifica del ciclo avvia/ferma

Serve a stabilire **dove** è il problema quando "il pulsante Ferma non
funziona": nella finestra o nel server. Fa un giro completo di avvio e
arresto di un timesheet reale e rilegge il record dal server per
controllare che l'ora di fine sia stata registrata.

```bash
.venv\Scripts\python.exe tools\verify_fix.py
.venv\Scripts\python.exe tools\verify_fix.py --customer 7
```

Usa la configurazione già salvata in `%APPDATA%\KimaiClient\config.json`,
quindi va eseguito **dopo** aver aperto le Impostazioni e premuto "Prova".
Il token non viene stampato.

- Se finisce con `TUTTO OK`, il server accetta e chiude i record: il
  problema è nell'interfaccia.
- Se fallisce la lettura di `end`, il problema non è nell'interfaccia.

Attenzione: lo script crea un record reale per qualche secondo. Non è una
simulazione.

## Note tecniche

- Tutte le finestre passano da `AppController`: **non chiamano mai l'API Kimai direttamente**.
- Il client HTTP usa `requests` con sessione iniettata per i test (trasporto finto).
- Le stringhe visibili sono tutte in italiano e centralizzate in `kemai_client/i18n.py`.
- Il file di log locale (`%APPDATA%\KimaiClient\kimai.log`) ruota a 512 KB, massimo 3 backup.
- Il token **non compare mai nel log**: gli errori usano un canale separato
  (messaggio breve a schermo, dettaglio tecnico solo nel file).
- Tutte le operazioni Tkinter girano nel **main thread**; pystray usa un **thread daemon**
  (`run_detached()`).
- Ogni uscita dell'app (File → Esci, Modifica → Esci, menu del vassoio, X della finestra)
  passa da un unico `exit_sequence` in `kemai_client/exit_handler.py`: ferma il timesheet,
  chiude il vassoio e distrugge la finestra, in quest'ordine.
- I test usano **una sola root Tkinter per sessione** (`tests/conftest.py`): crearne e
  distruggerne diverse in sequenza fa fallire `tk.Tk()` in modo intermittente su Windows.

## Per sviluppatori

Guida di onboarding per chi entra nel progetto: [`docs/onboarding/README.md`](docs/onboarding/README.md).

## Guida all'uso

Per gli utenti finali, una guida passo-passo: [`docs/guide/uso.md`](docs/guide/uso.md).

Contiene sezioni su connessione, sessioni (avvia/ferma, cronometro,
arrotondamento 15 min), progetti/clienti e errori comuni.

## Licenza

Fatene ciò che volete. **Nessuna garanzia di nessun tipo.** Non sono
responsabile di danni, dati persi o cose che succedono mentre il cronometro
è attivo e l'applicazione si blocca all'improvviso.
