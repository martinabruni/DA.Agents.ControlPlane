---
name: to-pr
description: "Apri una Pull Request GitHub a partire da modifiche e commit già esistenti, verificando repository, branch, issue, commit, push e associazione finale. Usa questa skill solo quando l'utente chiede esplicitamente di pubblicare il lavoro corrente come PR; non usarla automaticamente, non modificare il codice e non eseguire il merge."
disable-model-invocation: true
compatibility: "Richiede un repository Git, accesso al remote GitHub e uno strumento GitHub autenticato (preferibilmente gh) per leggere issue e creare PR."
---

# To PR

Apri una Pull Request per lavoro già implementato. Questa skill è esclusivamente di pubblicazione: non implementare funzionalità, non correggere il codice e non creare commit salvo necessità stretta per completare la pubblicazione.

## Regole di sicurezza

- Non operare sul branch di default: se il branch corrente è quello di default, fermati.
- Non fare `force push`, `reset`, `rebase`, riscrittura dei commit o modifiche al codice.
- Non fare merge e non chiudere manualmente issue o PR.
- Non creare una PR vuota. Se non ci sono commit o modifiche pubblicabili, informa l'utente e fermati.
- Non creare la PR se l'issue risolta non è determinabile con sufficiente certezza. Se più issue sono plausibili, fermati e chiedi quale associare.
- Non mostrare segreti, token, credenziali, connection string o contenuti sensibili; cita solo percorsi e descrizioni sintetiche.
- Prima di ogni operazione remota distruttiva o pubblica, verifica di avere il repository e il remote corretti.

## Procedura

### 1. Verifica il contesto Git

Raccogli senza modificare il repository:

- root del repository, stato working tree e branch corrente;
- branch di default del repository remoto;
- URL e nome del remote GitHub;
- tracking branch e divergenza rispetto al remote;
- commit locali che costituiscono il lavoro da pubblicare;
- eventuali modifiche non committate.

Se ci sono modifiche non committate, non includerle silenziosamente nella PR. Segnalale e chiedi all'utente di indicare se il lavoro è già completo; crea nuovi commit solo se strettamente necessario e autorizzato dal contesto. Non includere file non pertinenti.

Determina il branch di default dal repository remoto o da GitHub, non assumere sempre `main`. Se non è possibile determinarlo, fermati.

### 2. Identifica l'issue

Cerca l'issue di riferimento usando, in quest'ordine, metadati del branch, messaggi dei commit, riferimenti GitHub e contesto già fornito dall'utente. Verifica che numero, repository e contenuto dell'issue siano coerenti con i commit.

Non dedurre un'issue solo da una corrispondenza vaga nel testo. Se non trovi una issue con sufficiente certezza, fermati e chiedi il numero o l'URL. Se ne trovi più di una plausibile, non scegliere autonomamente.

### 3. Delimita i commit

Confronta il branch corrente con il branch di default e identifica i commit che saranno inclusi nella PR. Usa il range corretto rispetto al punto di divergenza e verifica che i commit appartengano alla issue individuata.

Se il branch non contiene commit o differenze pubblicabili, fermati. Non alterare la storia per rendere il range artificialmente non vuoto.

### 4. Prepara titolo e descrizione

Genera un titolo breve e specifico, coerente con il cambiamento effettivo, senza prefissi inventati o riferimenti non verificati.

Genera una descrizione sintetica con questa struttura:

```markdown
## Summary
- <modifica principale>

## Tests
- <test eseguiti e risultato>
- Nessun test eseguito, se applicabile

## Notes
- <nota rilevante, rischio o verifica non completabile>

Closes #<numero-issue>
```

La closing keyword deve riferirsi all'issue identificata e usare il repository corretto. Non dichiarare test, associazioni o verifiche non effettuati.

### 5. Pubblica il branch

Se il branch remoto non contiene gli ultimi commit, esegui un push normale e non forzato verso il remote corretto, preservando il tracking branch quando possibile. Se il push fallisce per autenticazione, permessi, divergenza o altra causa, non usare force push: riporta l'errore e fermati.

### 6. Crea e verifica la PR

Crea una PR dal branch corrente verso il branch di default, usando il titolo e la descrizione preparati. Non creare una seconda PR se GitHub segnala che ne esiste già una per lo stesso head e base: recupera e verifica quella esistente, oppure segnala il conflitto.

Dopo la creazione, verifica quando possibile:

- numero e URL della PR;
- head branch e base branch;
- commit inclusi;
- issue associata tramite la closing keyword o i riferimenti GitHub.

Se una verifica remota non è possibile, dichiaralo esplicitamente invece di presentarla come completata.

## Output finale

Restituisci sempre:

- numero e URL della PR;
- branch sorgente e branch target;
- issue associata;
- elenco sintetico dei commit inclusi;
- push eseguito o già aggiornato;
- avvisi e verifiche non completabili.

Se la procedura si interrompe, indica il motivo preciso e l'azione richiesta all'utente. Non presentare una PR come creata se la creazione o l'associazione non è stata verificata.
