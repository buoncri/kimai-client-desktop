# Workflow Pi + Lemonade (aggiornato 2026-12-14)

Hardware ridotto: Lemonade Server (llama.cpp, Vulkan) + Pi Agent + pi-subagents + pi-superpowers.
Criteri: qualita' batte velocita'; un solo modello alla volta in VRAM (swap 8-30 s).

## Mappa ruoli

| Fase | Ruolo | Modello | Note |
|---|---|---|---|
| F0 | main session (pi-superpowers) | Inkling-2-Mini-Cyber-Coder | default dal 2026-12-14 (finetune coding; precedente Inkling-2-Mini base), thinking low, delega al primo turno |
| F1 | oracle | Qwen3.8-35B | piano con file:line, domande prima del piano |
| F2 | worker | Qwen3.8-35B | titolare. Prova A (granite-4.2-8b, 2026-12-14) chiusa: patch corretta e più concisa, ma 3-5× più lento (5,6 t/s, decode che degrada) e deraglia su file fuori scope |
| F3 | reviewer | Inkling-2-Mini-Cyber-Coder | titolare dal 2026-12-14: probe 3 diff = 7/7 difetti, 0 falsi positivi; fallback Qwen4-Fable (forte su diff complessi, più lento) |
| Scout | scout | granite-4.2-3b-GGUF-Q4_K_M | dal 2026-12-14 (bench: 22,6 t/s, tool 2,4 s); fallback granite-4.0-h-tiny (tool 1,2 s/call) |
| Delegate/Researcher/Evidence-auditor | - | Qwen3.8-35B | GLM rimosso dal parco il 2026-12-04 |

## Modelli ritirati (evitare nuovi test)
| Modello | Motivo del ritiro |
|---|---|
| Ornith-1.5-9B | timeout 1800 s come reviewer (decode 5-8 t/s + think alto) |
| Flint-39.8B | tutti i quant rimossi (Q2/Q3/IQ4), entry recipe_options rimosse |
| SmolLM3-3B | no tool-calling affidabile (descrive invece di chiamare tool) |
| Qwen3.5-4B | tool-calling OK ma piu' lento di Granite; rimosso dal disco |
| FrogNano-4B | rimosso completamente; era reviewer di routine |
| MiMo-9B | ritirato (lento, ~5 t/s) |
| Tess-4.1-35B | ritirato il 2026-12-14: probe reviewer 2,5/7 (si ferma al primo problema), fallback ora Qwen4-Fable |
| GLM-4.7-Flash | non più assegnato (2026-12-04): più lento e meno affidabile di Qwen; ruoli delegate/researcher/evidence-auditor passati a Qwen3.8 |

## Config attuale
- defaultModel = Inkling-2-Mini-Cyber-Coder-Q4_K_M (lemonade), thinking low via `modelThinkingLevels` (dal 2026-12-14; precedente Inkling-2-Mini-GGUF-UD-Q4_K_XL)
- agentOverrides: worker=Qwen3.8; oracle=Qwen3.8; delegate/researcher/evidence-auditor=Qwen3.8; reviewer=Inkling-2-Mini-Cyber-Coder (fallback Qwen4-Fable); scout=granite-4.2-3b (fallback granite-4.0-h-tiny)
- `modelThinkingLevels: { "lemonade/Inkling-2-Mini-GGUF-UD-Q4_K_XL": "low", "lemonade/Inkling-2-Mini-Cyber-Coder-Q4_K_M": "low" }` (il thinking di Inkling non e' disattivabile del tutto)
- Bench Granite 2026-12-14 (protocollo unico): 4.0-h-tiny 15,7 t/s + tool 1,2 s; 4.2-3b 22,6 t/s + tool 2,4 s; 4.2-8b 9,9 t/s + tool 5,5 s — tutti e 3 tool-calling OK
- Profili: `locale` e `esterno-oracle` (oracle = modello esterno importante)
- Caricamento: `/subagents-load-profile <id>`
- pi-provider-lemonade v1.5.0, auto-discovery; nessun `models.ini`

## Invocazione subagent
```json
subagent({ "agent": "oracle", "task": "..." })
```
- Nomi minuscoli; `max_runtime_ms` va top-level, non nel testo del prompt.
- Prompt di delega: magro e imperativo (prima riga = azione; divieti; task compatto; report minimo).

## Regole operative
- Baseline test: "298 passed" (aggiornare a ogni commit)
- Test: `.venv\Scripts\python.exe -m pytest`
- Server HTTP porta 13305 (`NO_PROXY=127.0.0.1`)
- Riavvio Lemonade via app utente; verificare processo + API
- Timeout worker: 30 min troppo basso per refactor multi-file su macchina lenta; usare 60+ min o nessun `max_runtime_ms`
- Backup prima di ogni modifica

## Chiusura task — checklist obbligatoria

Prima di dichiarare un task fatto, TUTTE le voci:

1. Riga `Task N: complete (commit <sha>, ...)` nel ledger del piano,
   scritta SUBITO dopo il commit, non in un momento successivo.
2. Esistono `task-N-report.md` e `task-N-review.diff` nel ledger del piano.
3. `git status` pulito (untracked dichiarati accettati).
4. Suite verde (ultimo conteggio noto).
5. Nessuna modifica fuori scope del task.

## Regole esplicite

- Mai commit/merge/push senza conferma esplicita dell'utente.
- Mai aggregare in un commit modifiche preesistenti non proprie.
- Durante fix round o re-review: non fermarsi a metà.
- Regola di ripristino: al ripartenza leggere ledger + git log/status +
  suite e riprendere dal primo task senza `Task N: complete`.
- Verifica chiusura: `python tools/check_task_closure.py --ledger <path> --task N`
  (exit 0 = ok; exit 1 = elenco mancanze).
- **Riga finale obbligatoria**: ogni turno del main termina con
  `ATTESA CONFERMA: <cosa serve>` oppure `FATTO: <riepilogo>`. Se la sessione
  è ferma senza una di queste righe è un'anomalia (non un'attesa): il
  controller legge il tail della sessione e riprende con `pi --continue`.
- **Posizione artefatti**: `task-N-report.md` e `task-N-review.diff` vanno
  SEMPRE nella directory del ledger (`.superpowers/sdd/<piano>/`), mai in
  `docs/superpowers/plans/` (che contiene solo il piano).
- **Ripresa sessione**: sempre `pi --continue --model lemonade/<modello locale
  atteso>`; se compare un fallback su un modello esterno, fermarsi senza
  eseguire modifiche e segnalarlo.
- **Anti-loop**: lo stesso tool call ripetuto identico 2 volte → cambiare
  approccio; 3 volte → fermarsi e riportare il blocco.
- **Quoting shell**: la shell di Pi è Git Bash: non mescolare sintassi
  PowerShell nei comandi bash; per comandi complessi scrivere uno script su
  file (`.ps1`/`.sh`) e lanciarlo.
- **`max_tokens` minimi per ruolo**: reviewer ≥ 1500, oracle ≥ 2000, report
  worker ≥ 800 (sotto, i modelli reasoning possono finire con content vuoto
  o troncato).
- **Linguaggio**: evita l'abuso di terminologia tecnica in inglese; usa un
  linguaggio semplice e chiaro (in italiano). Le parole inglesi solo quando
  sono un nome proprio (file, comando, campo) o non hanno un equivalente
  italiano altrettanto chiaro.

## Lezioni chiave
- Verifica sempre sul grezzo; non fidarsi della parafrasi del main.
- Interruttori generativi: qwen -> `--reasoning on/off` + `enable_thinking`; gpt-oss -> `reasoning_effort`.
- Prompt magri con qwen think-ON.
- L'oracle tende a delegare se il prompt dice "esegui": chiedergli esplicitamente di leggere/verificare e NON lanciare subagent.
- Nei micro-refactor il costo del ciclo (~1h30m) sta nell'oracle in thinking alto, non nel worker; sui refactor meccanici l'oracle è opzionale.
- Ciclo senza oracle (2 rinomine): ~7 min totali (worker 6 min, reviewer 30 s). Risparmio ~12×.
- Il reviewer non va mai saltato: titolare Inkling-2-Mini-Cyber-Coder, fallback esplicito (Qwen4-Fable, poi Qwen3.8), poi si chiude.
- Profili pi-subagents hand-authored validi (`SubagentProfileFile`).
- `models.ini` assente: config via auto-discovery + override in `models.json`.

## Inkling-2-Mini (main/default fino al 2026-12-14)
- Probe 2026-12-04 (Lemonade CPU, ctx 65536, reasoning low): ~9,5-10,1 t/s, TTFT 1-9 s.
- Passati: tool-calling (read/edit/verify), micro-task pytest (4/4, ma 8 turni e nessun report finale), review diff (P0 corretto, REJECT), planning con spec completa (file:line + test, ma 193 s), delega al primo turno (34 s).
- Limiti noti: thinking non disattivabile (`none` genera comunque reasoning); `max_tokens` bassi possono produrre output vuoto; ~19,8 GB di working set (3,7 GB liberi su 31 GB); contesto 1M nominale non attivo (server a 65k).
- Rischio model card: loop di reasoning, istruzioni/convenzioni meno affidabili, possibili azioni distruttive senza conferma. Per questo resta **main con thinking low**, non worker; le modifiche distruttive richiedono conferma esplicita.
- Se il main entra in loop o e' troppo lento: riportare `defaultModel` a Qwen3.8 (backup in `~/.pi/agent/backups/`).

## Inkling-2-Mini-Cyber-Coder (main + reviewer, dal 2026-12-14)
- miles76/Inkling-2-Mini-Cyber-Coder:Q4_K_M (17,2 GB), finetune coding di Inkling-2-Mini; registrato in Lemonade con mmproj (vision), prova di carico OK.
- Probe reviewer 2026-12-14 su 3 diff (bug seminati / pulito / swallowed+test+race): 7/7 difetti trovati, verdict corretti (3 CHANGES_REQUESTED + 1 APPROVED), 0 veri falsi positivi; 58-85 s e 274-463 tok a review.
- Confronto Tess-4.1 sullo stesso set: 17-20 s ma 2,5/7 (si ferma al primo problema e non riesamina il resto del diff).
- Limiti identici alla family Inkling: thinking non disattivabile (low), `max_tokens` >= 1500 per review altrimenti `finish=length` con content vuoto.
- Rollback: backup `~/.pi/agent/settings.json.bak-cybercoder-main-20261214` e `~/.pi/agent/settings.json.bak-reviewer-cybercoder-20261214`.

## Workflow
- **Modello esterno importante** -> fa il piano -> lo mette in `docs/`
- **Pi (locale)** -> esegue gli agenti (worker, reviewer, scout) usando il piano da `docs/`
- Oracle = Qwen3.8-35B (profilo locale)
- Regola: prima di agire, chiedere conferma all'utente

## Stato attuale
- Baseline: 298 passed su branch `main`
- Completati: duplicati/costanti, dead geometry, fix overlap 15min, estrazione `round_up_to_15min`, naming (interne/UI/composizione/helper), onboarding `docs/onboarding/` (README, architettura, convenzioni, glossario, first-task) + link in README
- Ruoli: oracle/worker/delegate/researcher/auditor Qwen3.8, reviewer Inkling-2-Mini-Cyber-Coder (fallback Qwen4-Fable; richiede checklist chiusa e timeout 60+ min), scout granite-4.2-3b (fallback granite-4.0-h-tiny)
- Ritirati: MiMo (lento), FrogNano (sperimentale), Tiel-Coder (ridondante vs Qwen), GLM-4.7-Flash (non assegnato)
- Inkling-2-Mini promosso a main/default il 2026-12-04 (probe: tool-calling, review, planning e delega tutti passati)
- Inkling-2-Mini-Cyber-Coder promosso a main/default + reviewer il 2026-12-14 (probe review 7/7; backup settings.json.bak-*)
- Nota: i worker Pi possono fermarsi a un task se il reviewer entra in modalità "interview" senza accesso a git/test; per doc brevi conviene completare manualmente e validare con pytest + grep.
