---
name: code-flow-canvas
description: Trasforma un flusso di codice in un canvas HTML a blocchi, con percorsi e corsie ricavati dall'implementazione.
disable-model-invocation: true
user-invocable: true
---

# Code flow canvas

Uso: `/code-flow-canvas <flusso, funzionalità, entry point o file da spiegare> [esclusioni o destinazione]`.

## 1. Segui il codice

Parti dall'input effettivo (rotta, evento, comando, callback o funzione) e segui le chiamate fino all'output e agli effetti osservabili. Usa il contesto della conversazione se identifica già il flusso; chiedi un punto di partenza solo se restano più interpretazioni sostanziali. Leggi anche configurazione, wiring e test mirati quando servono a distinguere implementazioni o confermare un ramo. Non eseguire il codice analizzato né chiamare i suoi servizi.

Traccia i percorsi effettivamente presenti: input e guardie, ritorni anticipati, trasformazioni, cambi di stato, I/O, errori gestiti, cicli, politiche di retry e passaggi asincroni. Distingui la risposta immediata dal lavoro pianificato e il completamento parziale da quello finale. Indica come confine ciò che non è verificabile; non inventare chiamate o rami per raggiungere una simmetria visiva.

Per impostazione predefinita ometti i blocchi dedicati ai log e ai lock. Conserva però gli esiti visibili che cambiano il flusso, per esempio una richiesta respinta o un ritorno anticipato, senza illustrare la meccanica del lock. Rispetta eventuali inclusioni o esclusioni esplicite dell'utente.

## 2. Ricava due dimensioni indipendenti

- **Contesti** (schede): rispondono a «quale percorso sto seguendo?». Separa scenari con ingressi diversi, percorsi alternativi o fasi abbastanza autonome da leggere separatamente. Per un flusso breve basta un contesto. Ordina le schede per come si incontrano o si usano.
- **Aree** (corsie): rispondono a «chi esegue questo passo?». Ricavale dalle responsabilità reali, non dal numero di cartelle o classi. Un backend orchestrato può avere trigger, orchestratore, activity e persistenza; un import da CLI può avere comando, parser e writer; una UI può avere evento, stato e rendering. Sono esempi, non una tassonomia. Onora le corsie richieste dall'utente, anche se vuote in una singola scheda, senza attribuire loro operazioni inesistenti.

Raggruppa in un blocco le istruzioni che realizzano una singola azione osservabile. Metti il nome dell'azione nel titolo, cosa riceve e cosa produce nel dettaglio; usa i nomi del codice solo dove aiutano a risalire al sorgente. Cita file e simbolo o riga precisi per ogni blocco. Etichetta ogni uscita con la condizione o il passaggio reale; non usare il numero del blocco come sostituto della condizione. Rappresenta ritorni, rejoin, cicli e salti tra schede con collegamenti espliciti. Nei rami concorrenti spiega quando si separano e quando si ricongiungono, senza imporre un ordine tra operazioni parallele.

## 3. Genera e verifica la pagina

Leggi [il contratto dati](references/flow-data.md) prima di costruire il modello. Scrivi il JSON di lavoro nell'area temporanea della sessione e genera l'HTML con il renderer incluso, senza riscrivere il template. Usa la lingua dell'utente per titoli e dettagli; l'interfaccia inclusa è italiana per `lang: "it"` e inglese negli altri casi.

Sostituisci `<skill-dir>` con il percorso assoluto della directory che contiene questo `SKILL.md`, e usa percorsi di input e output risolti nel contesto del progetto o della sessione.

```text
python "<skill-dir>/scripts/render.py" "<flow.json>" "<destinazione.html>"
```

Il renderer usa solo Python 3 e crea un singolo HTML apribile offline. Usa la destinazione chiesta dall'utente; altrimenti salva negli artefatti della sessione, se disponibili, o nella directory di documentazione del progetto. Scegli un nome descrittivo non già occupato; per un aggiornamento esplicitamente richiesto usa `--overwrite`. Non modificare il codice analizzato.

Confronta le condizioni dei rami e i riferimenti con il sorgente: il renderer valida struttura, ID e raggiungibilità, non la fedeltà semantica. Se hai un browser locale, verifica almeno una selezione, un cambio di scheda e un collegamento tra contesti, se presente. Apri la pagina nel pannello del browser se disponibile e restituisci il percorso dell'HTML.
