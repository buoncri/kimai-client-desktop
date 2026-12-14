# Spec: Team pipeline + Documentazione (2026-12-14)

## Scopo

Piano unico a due strade ("approccio A") per (1) irreggimentare il processo di lavoro
della squadra subagent Pi + Lemonade e (2) rinnovare la documentazione del progetto.
L'esecuzione stessa dei task reali (T3, T7) è il monitoraggio della pipeline: ogni task
chiuso con il nuovo processo produce un'osservazione scritta nel ledger.

## Contesto

- Piano precedente `2026-12-09-error-handling-robustness` completato (286 passed), ma con
  problemi di processo: ledger non aggiornato in tempo (Task 7/8 mancanti), review del
  Task 7 e review finale mai documentate, merge + push eseguiti nonostante il vincolo
  "no merge/push", commit docs che aggregava modifiche preesistenti dell'utente.
- Hardware: un solo modello LLM in VRAM (`max_models.llm=1`, swap 8-30 s): **nessun
  task subagent in parallelo**, tutto in serie.
- Ruoli attuali: main=Inkling-2-Mini, oracle/worker=Qwen3.8-35B, reviewer=Tess-4.1-35B,
  scout=Granite-4.0-h-tiny, delegate=Ling-3.0-tiny.
- Baseline test: 286 passed (`.venv\Scripts\python.exe -m pytest -q`).

## Vincoli

- Italiano per documentazione e comunicazione.
- Nessuna modifica a `settings.json`, profili Pi, `user_models.json` senza conferma.
- Nessun commit/merge/push (di alcun tipo) senza conferma esplicita dell'utente.
- Mai aggregare in un commit modifiche preesistenti non proprie.
- Mai indebolire test; suite sempre verde alla chiusura di ogni task.
- Task eseguiti uno alla volta; al ripartenza si riprende dal primo task non `complete`.
- I file note non committabili (bench/rag-eval e note sui test subagent) restano tali.

## Track 1 — Team (procedure + controlli)

### T1 Procedure di chiusura nel workflow

Aggiornare `pi-bonk-workflow.md` con due nuove sezioni:

1. **Chiusura task — checklist obbligatoria** (tutte le voci richieste prima di
   dichiarare un task fatto):
   - riga `Task N: complete (commit <sha>, ...)` scritta nel ledger **subito dopo** il
     commit, non in un momento successivo;
   - esistono `task-N-report.md` e `task-N-review.diff` nel ledger del piano;
   - `git status --porcelain` pulito (o solo untracked dichiarati e accettati);
   - suite verde (ultimo conteggio noto);
   - nessuna modifica fuori scope del task.
2. **Regole esplicite**:
   - mai commit/merge/push senza conferma dell'utente;
   - mai aggregare modifiche preesistenti in un commit;
   - durante un fix round o re-review non fermarsi a metà;
   - **Regola di ripristino**: al ripartenza, leggere ledger + git log/status + suite e
     riprendere dal primo task senza `Task N: complete`.

### T2 Script di verifica chiusura

`tools/check_task_closure.py` (Python, zero dipendenze esterne):

- Input: `--ledger <progress.md>` (default: ledger SDD corrente), `--task N`,
  opzioni `--require-clean-git` (default) e `--last-commit <sha>`.
- Verifiche:
  1. il ledger contiene `Task N: complete`;
  2. esistono `task-N-report.md` e `task-N-review.diff` nella stessa cartella del ledger;
  3. `git status --porcelain` è vuoto (se `--require-clean-git`);
  4. opzionale: `--last-commit` compare nella riga `complete`.
- Output: elenco mancanze su stdout; exit 0 se tutto OK, exit 1 altrimenti.
- Test pytest (`tests/test_task_closure.py`): ledger completo → exit 0; riga mancante →
  exit 1 e nome mancanza; report/review mancanti → segnalati; git sporco → segnalato.

### T3 Task reale #1 con la squadra → OSSERVAZIONE 1

- Task di codice piccolo su questo repo, **approvato dall'utente** prima di partire.
- Esecuzione col nuovo processo (T1+T2): worker → reviewer → checklist chiusura →
  script T2.
- Dopo la chiusura, scrivere nel ledger `Osservazione pipeline 1:` con almeno:
  ledger aggiornato in tempo (sì/no), review documentata (sì/no), chiusura pulita
  (sì/no), violazioni/nota.
- Se emergono mancanze correggibili: correggere T1/T2 e annotarlo.

## Track 2 — Documentazione (priorità in ordine)

### T4 README rinnovata

Aggiornare `README.md`: stato attuale del progetto (funzionalità), requisiti,
installazione, avvio, struttura repo, come eseguire i test (riportare il conteggio reale al momento della modifica),
link a `docs/onboarding/`. Non inventare funzionalità non presenti.

### T5 Guida all'uso dell'app

Nuovo file `docs/guide/uso.md` per chi **usa** l'app (non chi la sviluppa):
- connessione/settings Kimai;
- sessioni di lavoro: start/stop, timer, arrotondamento 15 min;
- progetti e clienti (creazione, errori comuni);
- errori comuni: rete caduta, auth, cosa mostra l'UI.

### T6 Consolidamento note

- Creare struttura `docs/bench/` e spostarvi/riordinare `bench-results-2026-12-02-gemma4.md`,
  `bench-results-2026-12-03-lmstudio-vs-lemonade.md`, `rag-eval-2026-12-03/`
  (aggiornando eventuali link che li referenziano).
- **Commit caso per caso, solo dopo conferma dell'utente** per ogni spostamento/commit.
- Le note sui test dei subagent (e qualsiasi file indicato come non committabile)
  restano fuori dal repo.

### T7 Task reale #2 con la squadra → OSSERVAZIONE 2

Come T3, secondo task reale approvato; produce `Osservazione pipeline 2:` nel ledger.
Se T3 aveva forzato correzioni a T1/T2, T7 ne verifica la tenuta.

### T8 Verifica finale (AC)

- [ ] `tools/check_task_closure.py` verde su T3 e T7 (ledger, report, review, git pulito)
- [ ] Test dello script verdi (suite totale in crescita, mai in diminuzione)
- [ ] README aggiornata e link interni validi
- [ ] `docs/guide/uso.md` presente e coerente con l'UI reale
- [ ] `docs/bench/` strutturato; spostamenti committati solo con conferma
- [ ] Ledger del piano con tutte le righe `Task N: complete` + 2 osservazioni pipeline
- [ ] Zero commit/merge/push senza conferma durante tutto il piano
- [ ] Suite finale verde (≥ 286 + test nuovi di T2)

## Fuori scope

- Modifiche a config ruoli/modelli (settings.json, profili Pi).
- Nuovi bench o valutazioni di modelli.
- Modifiche funzionali all'app (fatta salva la scelta del task approvato per T3/T7).
- Push/merge su origin (solo su richiesta esplicita dell'utente).
