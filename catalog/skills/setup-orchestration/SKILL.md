---
name: setup-orchestration
description: "Aggiunge al repository le istruzioni di orchestrazione con sessioni figlie e worktree. Richiede che /setup-matt-pocock-skills sia gia stata completata nello stesso repository."
disable-model-invocation: true
---

# Setup orchestration

Installa nel repository corrente `docs/agents/orchestration.md` e il relativo
rimando nel file di istruzioni degli agenti. Usa il
[modello incluso](references/orchestration.md), senza dipendere dal checkout
originale di questa skill.

## 1. Verifica il prerequisito

Prima di apportare modifiche, verifica che `/setup-matt-pocock-skills` sia stata
eseguita e completata nel repository corrente, non soltanto installata globalmente.

- Individua `setup-matt-pocock-skills` tra le skill disponibili e leggi il suo `SKILL.md` per conoscere
  i suoi criteri di completamento. Se non e disponibile, fermati e segnala che
  non puoi verificare il prerequisito.
- Leggi `AGENTS.md` e `CLAUDE.md` alla radice, se presenti, e gli output del
  setup: `docs/agents/issue-tracker.md`, `docs/agents/domain.md` e, quando
  previsto dal setup, `docs/agents/triage-labels.md`. Verifica che la
  configurazione e i rimandi della sezione `## Agent skills` siano coerenti.
- Verifica il completamento nella conversazione disponibile. La sola presenza
  dei file non dimostra l'esecuzione della skill: in assenza di una conferma di
  completamento, usa `ask_user` per chiedere se
  `/setup-matt-pocock-skills` e gia stata completata in questo repository,
  offrendo "Si, completata" e "No, non completata".

Procedi solo con il completamento confermato e gli output richiesti presenti e
coerenti. Se il setup non e stato eseguito, e incompleto o la risposta e incerta,
fermati senza scrivere file e indica di eseguire prima
`/setup-matt-pocock-skills`. Lascia all'utente l'invocazione del prerequisito.

## 2. Prepara l'installazione

Leggi integralmente il modello incluso e l'eventuale
`docs/agents/orchestration.md` gia presente nel repository.

Scegli il file di istruzioni seguendo la stessa precedenza del prerequisito:
`CLAUDE.md` se esiste, altrimenti `AGENTS.md`. Aggiorna il file esistente senza
crearne un secondo. Se nessuno dei due esiste, il prerequisito non e completo:
torna alla condizione di arresto del passo 1.

Mostra un riepilogo dei file da creare o aggiornare. Quando un documento di
orchestrazione o una sezione equivalente contiene personalizzazioni rispetto al
modello, mostra le differenze e usa `ask_user` per concordare l'aggiornamento
prima di sostituirle. Conserva le modifiche estranee all'orchestrazione.

## 3. Installa documento e rimando

Crea `docs/agents/orchestration.md` con il contenuto del modello incluso,
integrando soltanto gli adattamenti concordati nel passo precedente. Se il
contenuto e gia quello richiesto, lascia il file invariato.

Nel file di istruzioni selezionato, aggiungi o aggiorna in posizione la seguente
sezione. Mantieni intatte le altre sezioni, in particolare `## Agent skills`.
Usa una sola sezione di orchestrazione e un solo rimando equivalente; una seconda
esecuzione a parita di contenuti deve lasciare entrambi i file invariati.

```markdown
## Orchestration

For requests that use `/implement` or `/implement-spec`, or involve many changes or research tasks, read and follow [docs/agents/orchestration.md](docs/agents/orchestration.md): ask for consent to parallelize before creating child sessions or worktrees.
```

Il modello e materiale da installare, non una richiesta di orchestrare questo
setup. Limita l'esecuzione alla configurazione locale dei due file: l'uso di
sessioni figlie e worktree avverra quando una richiesta successiva ricadra
nell'ambito del documento.

## 4. Verifica e concludi

Rileggi entrambi i file. Verifica che il rimando risolva al documento installato,
che tutte le otto sezioni del modello siano presenti, che gli eventuali
adattamenti concordati siano rispettati e che non siano stati introdotti
duplicati o modifiche alle istruzioni del prerequisito.

Segnala il completamento e i due percorsi configurati. Se un controllo fallisce,
riporta il blocco invece di dichiarare il setup completato. Lascia commit e push
a una richiesta separata dell'utente.
