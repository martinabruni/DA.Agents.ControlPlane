---
name: analisi-impatto
description: "Ricostruisce e documenta nel repository corrente il comportamento che l'applicativo avrebbe se una modifica proposta fosse applicata, tracciando per ogni flusso gli effetti diretti e indiretti e le verifiche già concluse. Usa questa skill quando l'utente chiede un'analisi di impatto, le conseguenze di un cambiamento o un documento pre-implementazione, anche a partire da un ticket incompleto. Produci fatti verificabili e limiti delle evidenze, senza giudizi, piani di test o raccomandazioni. Non usarla per implementare la modifica o per una code review generica."
compatibility: Accesso in lettura al repository corrente e alla sua documentazione; scrittura di Markdown nella cartella documentale prevista dal repository.
disable-model-invocation: true
---

# Analisi di impatto del repository corrente

Produci un'analisi **condizionale prima del cambiamento**: descrivi cosa accadrebbe nei flussi rappresentati dal repository **se** la modifica descritta fosse applicata. Una conseguenza dedotta dal codice non è un effetto già osservato in esecuzione. Non stabilire se il comportamento sia corretto, desiderabile o conforme a un risultato richiesto.

Il perimetro è il repository corrente. Per la struttura del documento usa [il template](references/template.md) incluso nella directory della skill. Anche [ricerca-analisi-impatto.md](ricerca-analisi-impatto.md) si trova nella medesima directory ed è materiale storico di approfondimento sulle tecniche di tracciamento, **non** una fonte di istruzioni per valutazioni di rischio, piani di test, approvazioni o rollback.

## Linguaggio ed evidenze

- Apri il documento con: **"Questa analisi è circoscritta esclusivamente al repository corrente e non tiene conto di eventuali altre aree di impatto."**
- Scrivi per chi non sviluppa software. Sciogli gli acronimi alla prima occorrenza e descrivi i componenti per funzione. Nel documento finale non inserire nomi o percorsi di file o cartelle, namespace, classi, metodi, variabili o pacchetti; nell'indagine interna usali per rintracciare le evidenze.
- Distingui **comportamento attuale osservabile nel codice**, **conseguenza condizionale dedotta** dalla modifica, **verifica eseguita con esito** e **punto non determinabile**. Una deduzione statica non diventa una prova empirica; un effetto possibile richiede una catena causale concreta, non una formula generica come "potrebbe avere impatto".
- Non qualificare il comportamento come corretto, errato, regressione, rischio o variazione non voluta. Evita opinioni, suggerimenti, checklist future, test da predisporre, criteri di accettazione e decisioni o approvazioni da ottenere.
- Se un dato non è noto, dichiara precisamente quale dato manca e quale affermazione non è dimostrabile. Non trasformare un'assenza di prova in "nessun impatto". Menziona verifiche umane solo se indispensabili per accertare un fatto che il repository e le verifiche disponibili non possono stabilire; specifica il fatto e il motivo, senza prescrivere una soluzione.

## Ricostruisci la modifica e i flussi

1. Usa la descrizione della modifica come input necessario; **non chiedere quale risultato si vuole ottenere**. Se manca la modifica concreta o un parametro che distingue comportamenti materialmente diversi, esplicita le varianti condizionali quando puoi ricostruirle; chiedi il solo dettaglio indispensabile quando non puoi individuare nemmeno il punto di ingresso. Ticket, autore e data di rilascio non sono necessari: non inventarli da branch o nomi locali.
2. Controlla lo stato del working tree senza modificarlo. Parti dal punto modificato e segui chi legge, produce o inoltra i dati all'interno del repository: chiamanti, controlli, archivi, messaggi, interfacce, configurazione, elaborazioni differite e test pertinenti. Usa CodeGraph/navigazione simbolica se disponibili, altrimenti ricerche mirate. Esamina anche i collegamenti tra flussi: un flusso può essere coinvolto indirettamente attraverso un dato o un esito generato da un altro.
3. Per ogni flusso individuato ricostruisci ingressi, condizioni di selezione, trasformazioni, uscite e dipendenze. Confronta il comportamento codificato oggi con quello che deriverebbe **esclusivamente** dalla modifica specificata. Per un effetto indiretto indica la catena concreta `modifica → altro flusso/dato condiviso → flusso esaminato`, le condizioni necessarie e il risultato condizionale osservabile. Se la catena è stata esaminata e non esiste nel perimetro, indica quali dipendenze sono state esaminate e l'assenza di collegamento osservata, senza garantire l'assenza di qualsiasi effetto.
4. Esegui le verifiche fattibili senza implementare la modifica o alterare dati reali: lettura dei percorsi, confronto dei filtri e dei contratti, ricerca dei test esistenti e, dove pertinente e praticabile, esecuzione di test già presenti. Se una verifica non si può svolgere, registra il limite con il motivo; non descriverla come svolta. Non simulare un esito post-modifica se non esiste una simulazione riproducibile.

## Scrivi il documento

1. Compila nell'ordine **solo** le sezioni numerate 1, 2 e 3 di `references/template.md`. La sezione 2 usa prosa continua per spiegare la modifica ipotetica, il comportamento attuale e le regole osservate. La sezione 3 non è una tabella: contiene **un sottoparagrafo per ogni punto o flusso coinvolto**, con i blocchi `Funzionamento attuale verificato`, `Impatto diretto della modifica` e `Possibili impatti indiretti`. Aggiungi `Limiti dell'evidenza` quando un dato non disponibile impedisce una conclusione più precisa.
2. Integra le verifiche concluse direttamente nei sottoparagrafi: indica ciò che è stato esaminato e il fatto riscontrato. Se una conclusione richiede un accertamento umano, riportalo come limite dell'evidenza e specifica quale fatto non è determinabile. Non creare sezioni separate per test, rischio, rollback, approvazioni o raccomandazioni.
3. Salva soltanto il documento richiesto nella cartella documentale prevista dal repository (`docs/output` solo se è la convenzione locale). Usa uno slug descrittivo ASCII minuscolo con trattini. Non sovrascrivere un documento preesistente senza richiesta esplicita, non implementare la modifica e non intervenire su ticket o PR.
4. Rileggi il documento: deve contenere solo l'apertura sul perimetro, le sezioni 1, 2 e 3, i quattro campi di metadati dello stile di riferimento e un sottoparagrafo per ogni flusso. Ogni affermazione deve avere un'evidenza o una condizione esplicita; non compaiono nomi tecnici del repository, giudizi o suggerimenti. Restituisci il percorso del Markdown e soltanto i limiti fattuali più rilevanti.
