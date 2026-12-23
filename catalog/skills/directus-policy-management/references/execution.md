# Esecuzione e prove delle policy

Leggere il ramo scelto dopo G0. G3 approva un insieme preciso di scritture:
il metodo operativo non modifica il suo perimetro.

## Ramo manuale

Usare questo ramo quando l'utente preferisce il Data Studio o non dispone di
un profilo API amministrativo. Il token amministrativo non serve per guidare
la configurazione attraverso la UI.

1. Confermare progetto/ambiente e raccogliere nomi di collection, campi,
   relazioni e valori attuali dalla UI. Chiedere soltanto le informazioni
   mancanti; gli screenshot possono contenere dati da non ripubblicare.
2. Prima di ogni passaggio che salva, mostrare l'oggetto interessato, il valore
   attuale, la modifica e l'impatto. Ottenere la conferma relativa al passaggio
   corrente o verificare che sia coperto dal piano G3 gia approvato.
3. Per la policy runtime, confermare i privilegi previsti. Nel caso read-only,
   Admin Access e App Access rimangono disattivati e tutte le azioni diverse
   da Read rimangono negate.
4. Per ogni collection, aprire Read, scegliere Item Permissions personalizzati
   e usare l'editor JSON. Incollare l'intero oggetto `permissions` approvato:
   abilitare semplicemente Read non imposta il controllo sui record.
5. Selezionare esattamente i campi `fields` nelle Field Permissions native.
   Se un campo non esiste, fermarsi e rivedere il piano con l'utente.
6. Invitare a salvare e riaprire il permesso. Raccogliere conferma del filtro
   JSON e dei campi effettivamente persistiti prima del passaggio successivo.
7. Configurare ruolo/utente e relative assegnazioni soltanto se inclusi nel
   piano. Rivedere policy dirette, ruolo e antenati; anche una seconda policy
   permissiva puo allargare l'accesso.

Fornire un solo passaggio alla volta se l'utente chiede di procedere con calma.
La conferma "salvato" prova il completamento del passaggio UI, non l'isolamento
del token runtime. Le prove API restano necessarie per dichiararlo verificato.

## Ramo API

Invocare `directus-cms` e riusare soltanto il suo trasporto autenticato.
Lo script esistente e un client generico, non un pianificatore delle policy.
L'agente deve costruire e presentare il diff prima di inviarlo.

### Ispezione in sola lettura

| Endpoint | Ispezione minima |
| --- | --- |
| `/server/info`, `/schema/snapshot` | Identificare progetto, versione e schema necessari; proiettare solo metadati non sensibili |
| `/fields/{collection}/{field}` | Tipo e default reali del flag di ammissione, se necessario |
| `/policies/{id}` | Nome, Admin Access, App Access della sola policy target |
| `/permissions` | Paginare e filtrare sulla policy target; campi, filtri, azioni, validation e presets |
| `/roles/{id}`, `/users/{id}` | Solo ID, stato, ruolo/antenati e assegnazioni di policy richieste |
| `/items/{collection}` | Baseline dei soli campi e record necessari al corpus concordato |
| `/users/me`, `/permissions/me` | Identita ed effettivi permessi del profilo runtime |

Confermare endpoint e struttura delle risposte sulla versione installata.
Evitare letture generali di utenti, invii di moduli o valori dei token.

### Pianificazione, applicazione e riconciliazione

1. Costruire una mappa collection/azione e distinguere `create`, `update`,
   `unchanged` ed eventuali eliminazioni da approvare esplicitamente.
2. Per ogni voce includere JSON del filtro, elenco dei campi, ID della policy
   target e ID del permesso esistente se da modificare. Gli ID del manifest
   esemplificativo o di un altro ambiente non sono ID del target.
3. Salvare snapshot precedente, payload minimi e impronta del piano in
   artifact non sensibili. Presentare G3 all'utente con conteggi e impatto.
4. Subito prima di scrivere, rileggere configurazione e assegnazioni. Una
   modifica concorrente invalida il confronto: fermarsi e richiedere
   approvazione del piano aggiornato, senza sovrascrivere l'altra modifica.
5. Solo dopo G3 usare `--confirm-write`, oppure `confirm_write=True` sul
   `Client` esistente. Registrare l'intento prima di ogni richiesta.
6. Nel caso verificato Directus 11.1.2, `POST /permissions` ha creato un array
   di definizioni con `policy`; `PATCH /permissions` ha aggiornato un array
   con gli ID esistenti. Verificare il formato supportato dal target: la
   documentazione corrente puo riportare anche formati o campi di altre versioni.
7. Rileggere i permessi persistiti. Confrontare filtri e assegnazioni con
   il piano; confrontare i campi come insieme, normalizzando solo l'ordine.
   Il successo HTTP non basta.
8. Una risposta fallita o interrotta richiede ispezione dello stato live prima
   di qualsiasi nuova scrittura. Nessun retry automatico: distinguere
   applicato, non applicato, parziale e incerto. Chiedere la decisione di
   recupero se non e gia coperta da un ripristino esplicitamente approvato.
9. Trattare un rollback come scrittura con impatto, non come licenza di
   ripristinare alla cieca l'intero snapshot o cancellare modifiche concorrenti.

Una riesecuzione con piano gia applicato deve produrre `unchanged`, non
duplicare i Read. Nessuna modifica implicita a Public, Administrator o ad altre
policy; nessuna concessione di scrittura all'identita runtime read-only.

## Prove non distruttive

Usare il profilo runtime confermato, verificando prima il suo ID tramite
`/users/me`. Il profilo amministrativo serve soltanto a preparare il baseline
e confermare l'esistenza delle fixture negative.

1. Paginare ogni collection ammessa senza filtro client sul corpus. Confrontare
   ID, conteggi e hash dei campi scalari con il baseline amministrativo.
2. Espandere lingue, giunzioni polimorfiche, blocchi, card e traduzioni con
   percorsi espliciti. Suddividere per tipo se la query diventerebbe troppo lunga.
3. Verificare testi e campi CTA, non soltanto la presenza di ID dei blocchi.
4. Richiedere direttamente e tramite espansione record esterni e campi
   riservati. Confrontare anche le liste filtrate sugli ID esclusi. Non
   considerare `null` come prova sufficiente: puo essere un valore dei dati
   oppure il risultato di una restrizione.
5. Registrare le fixture mancanti e gli esiti reali, senza chiamarle prove
   superate. Un record inesistente non prova il diniego a un record esistente.
6. Controllare `/permissions/me` e l'audit delle assegnazioni per il diniego
   di Create/Update/Delete/Share. Non inviare scritture distruttive con il
   token runtime per dimostrare che siano negate.

## Prove lifecycle approvate separatamente

G5 deve indicare collection/ID, campo, valore originale, valore temporaneo,
impatto sul sito e ripristino. Confermare il campione, anche in dev.

Rileggere e registrare valori e `date_updated`, effettuare una sola transizione
alla volta, verificare liste/accessi diretti/espansioni dei discendenti e
ripristinare il solo campo concordato dopo ogni prova. Controllare sia i record
che devono sparire sia quelli che devono restare leggibili.
Le lingue o altri metadati globali ammessi dal piano possono restare leggibili
quando una pagina viene revocata: confrontare il perimetro dei discendenti,
non imporre indiscriminatamente il diniego a tutte le collection.

Prima del ripristino confrontare lo stato live con quello prodotto dalla
prova: in caso di modifica concorrente fermarsi e chiedere all'utente come
riconciliare. Anche quando un'asserzione fallisce, ripristinare se lo stato
e ancora quello noto e il ripristino e stato approvato. In caso di esito di
scrittura incerto, ispezionare prima di decidere qualsiasi altra modifica.

Verificare il ritorno di ID e contenuti; trattare le variazioni normali di
`date_updated` e dei campi di audit come tali, senza falsificarle o azzerarle.
Se resta un ripristino non confermato, segnalarlo come blocco operativo.
