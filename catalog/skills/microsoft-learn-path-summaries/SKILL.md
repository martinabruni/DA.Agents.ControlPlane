---
name: microsoft-learn-path-summaries
description: "Trasforma un learning path Microsoft Learn in appunti di studio strutturati: crea la prima cartella lp-N libera e un file module-N.md per ogni modulo, con frontmatter, fonti, unità coperte, affidabilità e una sintesi organizzata in sezioni tematiche, paragrafi e liste puntate nello stile di lp-1/module-1.md. Usa questa skill ogni volta che l'utente fornisce o cita il link di un learning path Microsoft Learn e chiede riassunti, dispense, appunti per moduli o preparazione a un esame, anche se non specifica il formato lp-N. Se sono presenti domande d'esame, usale come checklist di copertura senza sostituire o alterare i contenuti ufficiali."
compatibility: "Richiede accesso alle pagine learn.microsoft.com tramite Microsoft Learn MCP; in alternativa può usare un fetcher web capace di leggere pagine HTML."
---

# Microsoft Learn Path Summaries

Crea appunti fedeli, completi e studiabili da un learning path Microsoft Learn. La fonte dei fatti è sempre Microsoft Learn; eventuali domande d'esame indicano cosa verificare con particolare attenzione, ma non sono una fonte da cui inventare contenuti.

## Input

Accetta:

- un URL di un learning path su `learn.microsoft.com`;
- facoltativamente, domande d'esame nel messaggio o in file accessibili;
- facoltativamente, una lingua di output. Se non è indicata, usa la lingua dell'utente.

Se manca l'URL del learning path, chiedilo. Se l'URL non identifica un learning path Microsoft Learn, spiega il problema e non creare output parziali.

## Output

Lavora nella cartella corrente dell'utente.

1. Elenca le directory che corrispondono esattamente a `lp-<numero>`.
2. Scegli il più piccolo intero positivo non ancora usato: `lp-1`, poi `lp-2`, e così via.
3. Crea quella directory senza modificare le directory `lp-N` esistenti.
4. Mantieni l'ordine dei moduli del learning path e crea:

```text
lp-N/
├── module-1.md
├── module-2.md
└── ...
```

Non creare file introduttivi, indici o risposte separate alle domande, salvo richiesta esplicita.

Ogni `module-N.md` deve avere esattamente questa forma:

```markdown
---
title: "Titolo ufficiale del modulo"
units:
  - "Titolo ufficiale dell'unità 1"
  - "Titolo ufficiale dell'unità 2"
ms_learn_url: "https://learn.microsoft.com/..."
reliability_percent: 95
---

## **Sezione tematica.**
Un paragrafo didattico che sintetizza i concetti della sezione, collegandoli con transizioni chiare e preservando dettagli, condizioni e conseguenze operative.

Quando serve a rendere più leggibile un’enumerazione, un confronto o una procedura, usa una lista puntata breve e significativa.
```

Usa titoli e URL ufficiali. `units` elenca tutte le unità di contenuto effettivamente riassunte, nell'ordine ufficiale. Non inserire nell'elenco quiz, knowledge check, riepiloghi o unità puramente introduttive/conclusive se non aggiungono concetti; includili solo quando contengono informazioni sostanziali confluite nella sintesi.

Il corpo della sintesi deve seguire lo stile di `lp-1/module-1.md`: organizzalo in sezioni tematiche ordinate secondo il percorso didattico, usando intestazioni di livello 2 nel formato `## **Titolo breve.**`, con il punto finale dentro il grassetto e il paragrafo esplicativo subito sotto. Mantieni una punteggiatura didattica e coerente: usa punti per chiudere le affermazioni autonome, punto e virgola per collegare elementi strettamente correlati nella stessa enumerazione e due punti prima di una spiegazione o di una lista; non lasciare sezioni o frasi informative senza punteggiatura finale. Nelle liste puntate in italiano, inizia normalmente ogni elemento con la minuscola quando completa la frase introduttiva, separa gli elementi con il punto e virgola e chiudi l’ultimo con il punto; usa il punto anche per un elemento autonomo. Non sostituire le intestazioni con etichette in grassetto dentro un paragrafo e non usare il grassetto per simulare nuove sezioni. Usa liste puntate quando migliorano la leggibilità di capacità, categorie, alternative, passaggi, confronti o principi; non trasformare però l’intero modulo in una sequenza di elenchi. Non aggiungere un titolo generale oltre al frontmatter, non usare tabelle o blocchi di codice e preferisci il codice inline per nomi di API, parametri, comandi ed esempi brevi. Può essere lungo quanto serve per conservare i dettagli importanti. Collega i concetti con transizioni didattiche, definisci i termini al primo uso e preserva prerequisiti, procedure, confronti, limiti, condizioni, configurazioni, esempi e conseguenze operative presenti nelle unità. Elimina ripetizioni, testo promozionale, istruzioni di navigazione e formule ridondanti.

## Raccolta delle fonti

1. Leggi la pagina completa del learning path per ricavare titolo, ordine, URL e numero dei moduli.
2. Apri la pagina completa di ogni modulo e ricava l'elenco ordinato delle unità.
3. Leggi il contenuto completo di ogni unità sostanziale. Non basare la sintesi su snippet dei risultati di ricerca.
4. Preferisci `microsoft_docs_fetch` per le pagine Microsoft Learn. Se non è disponibile, usa un fetcher web diretto. Usa la ricerca solo per trovare o correggere URL mancanti, poi apri la pagina completa.
5. Se una pagina è divisa in sezioni o il fetch è troncato, recupera tutte le sezioni prima di scrivere.
6. Non integrare blog, forum, memoria del modello o fonti non collegate dal percorso, a meno che l'utente non chieda esplicitamente fonti aggiuntive. In tal caso, non presentarle come contenuto ufficiale del learning path.

Prima di creare file, verifica che il numero e l'ordine dei moduli raccolti coincidano con l'indice del learning path. Se non riesci ad accedere a un modulo o a unità sostanziali, non fingere completezza: crea gli output solo quando il materiale recuperato consente una sintesi utile e segnala chiaramente quali fonti non erano accessibili.

## Uso delle domande d'esame

Quando l'utente fornisce domande d'esame:

1. Estrai da ogni domanda i concetti, le condizioni, le alternative e il livello di dettaglio richiesto.
2. Associa ogni concetto al modulo e alle unità pertinenti del learning path.
3. Verifica il concetto sulle unità ufficiali prima di inserirlo: una domanda può essere imprecisa, obsoleta o estranea al percorso.
4. Usa le domande come checklist durante la sintesi. Le sezioni e i paragrafi devono permettere di ragionare sulla risposta, includendo le distinzioni e i dettagli presenti nelle fonti, senza trasformarsi in un elenco di risposte.
5. Non aggiungere nozioni estranee solo per rispondere a una domanda che il learning path non tratta. Al termine, segnala nel messaggio finale le domande non coperte o solo parzialmente coperte dalle fonti.

La priorità resta duplice: coprire tutti i concetti sostanziali di tutte le unità senza ripetizioni e conservare abbastanza dettaglio perché lo studio delle sintesi permetta di rispondere alle domande pertinenti al learning path.

## Affidabilità

`reliability_percent` misura la fedeltà e la completezza della sintesi rispetto alle fonti effettivamente recuperate, non la sicurezza soggettiva nello stile di scrittura.

Parti da 100 e applica queste penalità, cumulandole quando necessario:

- `0-3` punti: compressione minima; tutte le unità sono state lette integralmente e i dettagli sostanziali sono preservati;
- `4-10` punti: compressione moderata o perdita di dettagli secondari che non cambia il significato;
- `11-20` punti: una sezione minore è ambigua, troncata o non accessibile, oppure la sintesi richiede una forte compressione;
- `21-40` punti: manca una parte sostanziale del modulo o alcune affermazioni richiedono inferenze non esplicite;
- oltre `40` punti: fonti insufficienti per un riassunto affidabile; non mascherare il problema con un file apparentemente completo.

Non assegnare mai `100` se hai omesso dettagli o se una fonte non è stata letta integralmente. Non aumentare il punteggio perché una nozione "sembra corretta" sulla base di conoscenza pregressa.

## Controllo finale

Prima di concludere, verifica per ogni file:

- numerazione e ordine corrispondono al learning path;
- titolo, URL e unità derivano dalle pagine ufficiali;
- tutte le unità sostanziali compaiono in `units` e sono rappresentate nel paragrafo;
- il corpo segue lo stile di `lp-1/module-1.md`: ogni sezione usa `## **Titolo breve.**` con il punto dentro il grassetto, il testo mantiene una punteggiatura completa e le liste puntate rispettano la convenzione punto e virgola negli elementi e punto nell’ultimo;
- non sono presenti affermazioni non supportate dalle fonti;
- dettagli distintivi e condizioni utili alle domande d'esame non sono stati appiattiti;
- la percentuale segue la rubrica e riflette eventuali lacune.

Nel messaggio finale indica la directory creata, il numero di moduli e qualsiasi lacuna di fonte o domanda non coperta. Non dichiarare successo completo se una verifica è fallita.
