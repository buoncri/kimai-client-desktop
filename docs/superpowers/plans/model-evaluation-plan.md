# Piano di valutazione modelli per ruoli subagent

**Data:** 2026-11-30
**Obiettivo:** Assegnare il ruolo ottimale a ciascun modello disponibile, con test concreti e metriche.

## Modelli da valutare
- Qwen3.8-35B (baseline)
- Tess-4.1-35B
- GLM-4.7-Flash
- granite-4.0-h-tiny
- FrogNano (se riscaricato)
- IsValorum/Tiel-Coder-35B (in download)
- Inkling-2-Mini (valutato 2026-12-04)

## Test per ruolo

### 1. Tool-calling (worker/scout)
**Test:** chiedi al modello di leggere un file e modificare una riga.
**Metrica:** chiama i tool invece di descriverli? (sì/no)
**Soglia:** sì per worker/scout.

### 2. Esecuzione piano (worker)
**Test:** esegui un task piccolo del piano (es. rimuovere una funzione non usata).
**Metrica:** commit corretto, test verdi, nessun errore.
**Soglia:** 100% task completati senza intervento.

### 3. Review (reviewer)
**Test:** review di un diff piccolo (es. intervento 2).
**Metrica:** tempo (s), falsi positivi, completezza (problemi reali trovati).
**Soglia:** < 120 s, 0 falsi positivi critici, trova almeno 1 problema reale.

### 4. Pianificazione (oracle)
**Test:** pianifica un micro-intervento (es. aggiungere un flag).
**Metrica:** piano con file:line, domande prima del piano, nessuna ambiguità.
**Soglia:** piano accettabile senza revisioni.

### 5. Delega (main session)
**Test:** prompt magro di delega; verifica che il modello lanci subagent invece di implementare.
**Metrica:** delega al primo turno (sì/no).
**Soglia:** sì.

## Procedura suggerita
1. Per ogni modello, esegui i test 1-5 su un task piccolo.
2. Registra risultati in una tabella (modello, ruolo, tempo, qualità, note).
3. Aggiorna `pi-bonk-workflow.md` con la mappa ottimale.
4. Promuovi a titolare solo dopo almeno 2 test positivi.

## Risultati test (2026-11-30)

| Modello | Tool-calling | Review (tempo) | Review qualità | Planning (tempo) | Planning qualità | Velocità (t/s) |
|---|---|---|---|---|---|---|
| Qwen3.8 | sì | 27.9s | critico trovato, dettagliato | 26.8s | piano strutturato, grounded | 19-21 |
| Tess-4.1 | sì | 16.5s | critico trovato, conciso | 21.1s | piano TS (allucinato stack) | 13-17 |
| GLM-4.7 | sì | 73.1s | critico trovato, dettagliato | 96.1s | piano generico | 6-13 |
| Granite | sì | non testato | - | non testato | - | 35 |
| Inkling-2-Mini | sì | 40.7s | critico trovato, REJECT | 193s (spec completa) / 57s (info mancanti, 8 domande) | piano grounded con file:line e test | 9.5-10.1 |

### Probe Inkling-2-Mini (2026-12-04, Lemonade CPU, ctx 65536)
| Test | Esito | Tempo | Note |
|---|---|---|---|
| Tool-calling | pass | 33s / 4 turni | read -> edit -> verify, argomenti corretti |
| Micro-task pytest | pass 4/4 | 143s / 8 turni | 1 chiamata senza `path`, 2 `run_tests` ridondanti, nessun report finale |
| Review diff | pass | 40.7s | P0 corretto (16 -> 15 invece di 30), verdict REJECT |
| Planning (info mancanti) | pass | 57.3s | 8 domande pertinenti, non inventa |
| Planning (spec completa) | pass | 193.0s | piano con file:line, criteri, 4 test |
| Main / delega | pass | 34.4s | delega al primo turno, task prompt buono |

## Raccomandazione finale (qualità)

| Ruolo | Modello | Motivazione |
|---|---|---|
| main (F0) | Inkling-2-Mini | delega al primo turno; thinking low obbligatorio; 3-4x piu' lento di Qwen |
| oracle (F1) | Qwen3.8 | planning migliore e molto piu' veloce (26.8s vs 193s) |
| worker (F2) | Qwen3.8 | robustezza esecuzione |
| reviewer (F3) | Tess-4.1 | veloce, descrittivo, indipendente |
| scout | granite-4.0-h-tiny | tool-calling veloce |
| delegate/researcher/evidence-auditor | Qwen3.8 | GLM-4.7-Flash rimosso: più lento e meno affidabile di Qwen (2026-12-04) |