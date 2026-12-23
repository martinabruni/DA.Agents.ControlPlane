# Modello del documento

Mantieni le sole sezioni numerate 1, 2 e 3. Il documento segue lo stile narrativo del documento di riferimento: metadati essenziali, descrizione in prosa e un sottoparagrafo strutturato per ogni flusso. Descrive il comportamento condizionale nel repository corrente, non valuta se sia giusto o sbagliato. Compila ogni voce solo con fatti riscontrati o conseguenze condizionali motivate; elimina le voci senza evidenze pertinenti. Non riportare identificatori tecnici o percorsi di file nel documento finale.

```markdown
Questa analisi è circoscritta esclusivamente al repository corrente e non tiene conto di eventuali altre aree di impatto.

# Analisi di impatto — [titolo della modifica]

## 1. Metadati
- Data dell'analisi: [data di redazione]
- Modifica analizzata: [descrizione sintetica della modifica ipotetica]
- Identificativo di origine: [se fornito; altrimenti Non fornito]
- Autore: [se fornito; altrimenti Non fornito]

## 2. Modifica e comportamento attuale
[Descrivere quali dati/regole cambierebbero e come il sistema li usa oggi. Precisare i parametri della modifica noti e quelli non forniti, senza giudizi sugli esiti.]

## 3. Comportamento dei punti e flussi coinvolti

### 3.1 [Nome comprensibile del primo flusso o punto]
**Funzionamento attuale verificato:** [ingressi, regole applicate, uscite descritte nel codice e verifica svolta.]

**Impatto diretto della modifica:** [condizione → comportamento che deriverebbe dal cambiamento; oppure nessun collegamento diretto individuato, specificando le dipendenze esaminate.]

**Possibili impatti indiretti:** [modifica → altro flusso o dato condiviso → questo flusso; condizioni necessarie e conseguenza osservabile. Se non è emersa una catena, indicare cosa è stato esaminato e il limite dell'indagine.]

**Limiti dell'evidenza:** [solo se un parametro o una dipendenza non determinabile impedisce un'affermazione più precisa.]

### 3.2 [Nome comprensibile del flusso successivo]
[Ripetere funzionamento attuale, impatto diretto, possibili impatti indiretti e limiti per ogni punto o flusso coinvolto. Non usare una tabella al posto dei sottoparagrafi.]

```
