---
name: directus-policy-management
description: Configura, modifica o replica policy Directus per un accesso runtime in sola lettura. Usa questa skill per guidare la configurazione manuale oppure applicare un piano API di Item Permissions JSON, Field Permissions, ruoli e identita dedicate, con conferme utente su perimetro, scritture, prove temporanee e attivita residue.
---

# Directus policy management

L'invocazione della skill non approva scritture CMS. Separare decisioni,
ispezione, piano approvato, applicazione e prove; gli step G0-G7 sono gate,
non un'autorizzazione implicita a completare quelli successivi.
Un gate bloccato o rinviato ferma le attivita che ne dipendono: raccogliere
la decisione mancante o riportare il blocco, senza proseguire con le scritture.

## G0 - Modalita

Chiedere tramite `ask_user` se procedere con guida **manuale**, esecuzione
**API** o sola ispezione/pianificazione. Una domanda alla volta, con scelte
quando utili. Se la decisione e gia esplicita nella richiesta corrente,
registrarla e chiedere soltanto cio che manca.

In tutti i gate, fermarsi sulle decisioni dell'utente non ancora confermate:
consentire di rifiutare, rinviare o cambiare il piano. I dettagli tecnici
gia accertabili dai file o da letture autorizzate non richiedono un
interrogatorio; le decisioni di accesso non si deducono da quei dettagli.

Leggere il ramo pertinente di [execution.md](references/execution.md).
Se pertinenti e presenti nella root del progetto target, consultare il runbook
`docs/directus-bob-access.md` e il manifest
`docs/reference/directus-bob-permissions.json` come fonti del caso BOB dev.
ID, 22 collection e conteggi sono specifici di quel campione. Se i documenti
non sono disponibili, ricostruire schema, regole e permessi dalle fonti del
progetto corrente e dalle letture autorizzate.

**Completato quando:** modalita e risultato richiesto sono espliciti.

## G1 - Ambiente e accesso

Confermare ambiente e progetto target anche con un solo profilo. Nel ramo
manuale raccogliere la conferma dalla UI, senza richiedere un token admin.
Nel ramo API invocare `directus-cms`, se non gia attiva, individuandola tra le
skill disponibili. Seguire le sue istruzioni per ricavare `<skill-dir>` dalla
directory del relativo `SKILL.md` e `<project-root>` dal progetto target.
Eseguire dalla root del progetto:

```powershell
python "<skill-dir>/scripts/directus.py" --root "<project-root>" environments
```

Fare scegliere i profili disponibili appropriati: amministrativo per le
operazioni autorizzate, runtime per le prove. Se il profilo richiesto manca,
fermarsi e far configurare quello, senza ripiegare su un altro ambiente.

Usare soltanto il trasporto esistente. Il client legge le credenziali
internamente: mantenere `directus.environments.local.json`, valori dei token
e attributi privati del client fuori dagli strumenti di lettura e dagli
output. Richiedere inserimento locale/manuale, mai credenziali in chat.

Verificare progetto, versione, stato e ID delle identita esistenti con letture
minime. Se l'identita runtime e nuova, registrarne la creazione ancora da
approvare in G3. La scelta dell'ambiente e il token admin non approvano modifiche.
Se la versione non supporta il modello di policy previsto, chiedere come
procedere; un upgrade del CMS non e parte implicita della replica.

**Completato quando:** target, modalita di accesso e identita sono confermati,
oppure il blocco di accesso e dichiarato senza scritture.

## G2 - Perimetro editoriale e identita

Ricostruire schema e percorsi del corpus prima di proporre permessi:
pagine, traduzioni, giunzioni polimorfiche, blocchi, card e relative traduzioni.
Leggere solo metadati e campi necessari, non invii dei moduli o utenti generici.

Chiedere conferma delle decisioni mancanti, una alla volta:

- Pagine/record ammessi, lingue, pubblicazione e rappresentazione
  dell'approvazione; durata dell'approvazione dopo gli aggiornamenti.
- Collection da coprire ora o per tipi editoriali futuri, significato dei
  blocchi condivisi e inclusione del testo Contattaci distinta dagli invii.
- Campi di testo/provenienza e label/URL delle CTA, rispetto ai campi riservati.
- Policy/ruolo/utente esistenti o nuovi, privilegi runtime e funzione owner.
- Eventuali cambi al default del flag, schema o valori gia presenti.

Non proporre un flag per ogni blocco quando l'approvazione concordata vive
sulla pagina. Un default false non corregge i record esistenti: un eventuale
bulk edit del solo flag deve avere selezione completa e approvazione propria.

Controllare policy dirette, policy del ruolo e antenati: i permessi sono
additivi. Per il caso read-only confermare Admin Access e App Access off e
assenza di Create/Update/Delete/Share.

**Completato quando:** corpus, regole, campi, identita e owner sono decisi;
gli elementi irrisolti restano esplicitamente fuori dalle scritture.

## G3 - Piano delle scritture

Preparare un diff non sensibile con target, ID effettivi, endpoint,
creazioni/aggiornamenti/invariati, conteggi e stato precedente. Per ogni
collection includere il JSON completo degli **Item Permissions** e
l'elenco `fields` delle **Field Permissions** native, senza wildcard.
Una pagina leggibile non concede automaticamente accesso al contenuto dei blocchi.
Se policy/ruolo/utente sono nuovi, approvare prima la loro creazione e
rileggere gli ID assegnati, poi approvare il piano dei permessi/assegnazioni
che li usa. Non inventare gli ID o riutilizzarli da un altro ambiente.

Verificare i percorsi effettivi e il discriminatore polimorfico. Nel caso
11.1.2, `_some` annidato sotto FK di card/traduzioni ha fallito; verificare
condizioni atomiche (usando il runbook del progetto se disponibile) e provarle in lettura sul target,
senza copiare filtri di un'altra versione o indebolirli per eliminare l'errore.

Mostrare impatto e cio che non cambia; chiedere approvazione esplicita del
piano esatto tramite `ask_user`, anche in dev. Distinguere le modifiche a
permessi da quelle a identita/assegnazioni, schema/default e contenuti:
ognuna richiede un'approvazione specifica, eventualmente come batch dichiarato.
La sola richiesta di vedere il piano non ne costituisce approvazione.
In modalita sola ispezione/pianificazione, consegnare il piano non eseguito
e fermarsi: applicarlo richiede una nuova richiesta e la relativa conferma.

**Completato quando:** piano consegnato in sola pianificazione, oppure decisione
registrata sul piano applicativo. Solo un piano approvato consente le scritture;
in caso di rifiuto o rinvio non viene inviata alcuna modifica.

## G4 - Applicazione e prove in lettura

Seguire il ramo manuale o API di [execution.md](references/execution.md).
Rileggere lo stato prima di scrivere: una modifica del piano o un conflitto
richiede nuova approvazione. Dopo il salvataggio confrontare filtri JSON,
campi, privilegi e assegnazioni persistiti con quanto approvato.

Eseguire le prove non distruttive della stessa reference con il profilo
runtime verificato, mai con quello amministrativo. Coprire tutte le collection
e relazioni concordate, letture senza filtro client, fixture esterne esistenti,
campi riservati ed effettivo diniego delle azioni di scrittura.
Se una prova di autorizzazione fallisce, fermare le attivita dipendenti e
presentare il problema. Un'eventuale correzione richiede un nuovo piano
approvato; non allargare i permessi soltanto per ottenere un esito positivo.

**Completato quando:** configurazione persistita e risultati delle letture
sono confrontati; eventuali esiti mancanti o falliti sono dichiarati.

## G5 - Prove temporanee sui contenuti

Revoca del flag e cambi di pubblicazione richiedono un'approvazione separata:
indicare collection/ID, campo, valori originali/temporanei, impatto sul sito e
ripristino. Confermare ambiente e campione; preferire dev o un campione di test.
L'approvazione delle policy non autorizza queste modifiche.

Seguire il protocollo lifecycle di [execution.md](references/execution.md).
Se l'utente rinvia le prove, registrarle come non eseguite.

**Completato quando:** prove e ripristino sono verificati, oppure il residuo
e esplicito; un ripristino incerto rimane un blocco operativo.

## G6 - Consegna del segreto

Confermare canale sicuro e responsabilita, senza leggere o riportare il valore.
Nel caso BOB, la decisione di riferimento e inserimento manuale in Azure
Key Vault e futura lettura dal backend/job: confermare cosa sia gia stato
deciso nella richiesta, cosa vada fatto ora e cosa resti manuale.

Una futura intenzione di salvare il token non equivale a consegna effettuata.
Distinguere scelta del vault, salvataggio, autorizzazioni e collegamento del
consumer; chiedere una nuova decisione per operazioni infrastrutturali.
Documentare rotazione/revoca e richiedere solo riferimenti non sensibili.
La pulizia di un profilo admin locale non implica revoca del token personale.

**Completato quando:** canale, owner e stato reale della consegna sono
documentati, compresi gli eventuali passaggi ancora da eseguire.

## G7 - Evidenze, residui e chiusura

Produrre runbook replicabile, manifest senza credenziali e un campione
consentito; registrare ambiente, versione e prove svolte/non svolte.
Chiedere autorizzazione per pubblicazione/aggiornamento del tracker e chiusura,
secondo le istruzioni del repository.

Se un criterio resta incompleto, chiedere conferma esplicita prima di
escluderlo dal perimetro di chiusura o trasferirlo ad altra attivita.
Le attivita residue restano dichiarate non completate; non spuntare come
consegnato un segreto che verra salvato in futuro.

Un piano delle policy non autorizza commit, push o deploy. Ottenere la
specifica autorizzazione per queste azioni e per un push che attivi deploy.
La sola creazione della skill non autorizza nessuna di queste operazioni.

**Completato quando:** risultato, prove e residui sono persistenti e coerenti
con il perimetro autorizzato; non rimangono scritture o consegne date per fatte.

## Fonti e compatibilita

- Runbook del progetto target, se disponibile: filtri verificati
  e differenza tra configurazione CMS e consegna manuale.
- [Directus access control](https://directus.com/docs/guides/auth/access-control):
  policy, utenti, ruoli, permessi additivi e campi.
- [Directus permissions API](https://directus.com/docs/api/permissions):
  endpoint di riferimento; confrontare payload con la versione installata.
- Test offline nella directory della skill (`tests/test_skill_contract.py`):
  eseguire dalla root del progetto target. I criteri e gli scenari BOB, se presenti
  sotto `tests/scenarios/directus-policy-management/` del progetto, integrano le verifiche.
