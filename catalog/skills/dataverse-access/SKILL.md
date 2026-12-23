---
name: dataverse-access
description: Collega la CLI Power Platform (pac) a un ambiente Dataverse/Dynamics con l'utenza dell'utente e legge in sola lettura metadati di tabelle e colonne. Invocala SEMPRE, prima di scrivere o modificare codice, quando l'operazione riguarda entità, tabelle, campi/colonne, nomi logici o di schema, option set/choice, lookup, relazioni, query o mapping Dataverse (es. aggiungere, rinominare o aggiornare un campo nei payload, nei contratti, nei test o in Server Logic) o qualunque concetto Dataverse da allineare verifica sull'ambiente reale i nomi e i tipi corretti invece di indovinarli. Usala anche quando l'utente chiede di collegarsi a Dataverse/Dynamics, verificare l'accesso o vedere metadati di un ambiente (es. *.crm4.dynamics.com), anche senza nominare pac. Non per work item Azure DevOps (usa l'MCP di Azure DevOps), né per scritture, deploy o modifiche allo schema.
---

# Dataverse access

Collega `pac` all'ambiente Dataverse richiesto e legge solo ciò che serve, senza modificare dati o schema. Le credenziali restano nel terminale dell'utente: non chiedere né stampare password, codici di accesso o token.

## Dati necessari

Leggi prima `.tracking.local/profile.json` (ignorato da Git, lo stesso file usato per l'MCP di Azure DevOps; non versionarlo e non salvarvi credenziali, password o token) e usa questi campi:

- `dataverse.url`: URL dell'ambiente (es. `https://<org>.crm4.dynamics.com/`).
- `dataverse.upn`: account (UPN) con cui eseguire le query `pac`. Un account diverso dal profilo `pac` attivo è comune (utenze esterne). Se serve, anche `dataverse.tenantId`.

Se il file o questi campi mancano, chiedi i valori al chiamante e proponi di salvarli nel file sotto `dataverse` (mantenendo gli altri campi, come quelli di Azure DevOps). Non deducibili da remote Git o dall'account `az`.

Perimetro di lettura: tabelle (nome logico) o area funzionale; se manca, chiedilo.

## Flusso

1. **Prerequisiti**: leggi `.tracking.local/profile.json` (URL e UPN), poi `pac auth list` e `pac auth who`. Confronta l'UPN, il tenant e l'ambiente con quelli salvati. `pac org list` mostra solo gli ambienti visibili al profilo attivo: se l'URL manca, l'account è quello sbagliato.
2. **Accesso**: se serve un nuovo profilo, fai eseguire all'utente `pac auth create --environment "<url>" --name "<nome>"`. L'utente sceglie l'account nella finestra Microsoft. `--username` richiede anche `--password`: non usarlo. `--deviceCode` richiede un passaggio interattivo; avvialo solo se l'utente è presente e non incollare il codice in chat. Un blocco «You don't have access to this» dopo il login è una policy (Conditional Access) o un permesso mancante: non aggirarlo, indica di aprire «More details» e coinvolgere l'amministratore.
3. **Verifica**: `pac auth who` deve mostrare il tenant atteso e `pac org list` l'ambiente marcato come attivo (`pac env select` se serve).
4. **Lettura metadati**: `pac modelbuilder build --environment "<url>" --outdirectory <cartella-temporanea> --entitynamesfilter "<tabella1;tabella2>"`. Il successo («Read N Entities») prova l'accesso ai metadati; elenca `Entities\` per i nomi. Scrivi l'output fuori dal repository (cartella della sessione) e rimuovilo a fine verifica.
5. **Lettura dati**: `pac env fetch --xml "<fetchxml>"` con `top` limitato; prima verifica che i metadati bastino. L'accesso ai metadati non garantisce la lettura delle righe, che dipende dai ruoli di sicurezza.

## Cosa evitare

- `pac auth token` restituisce un token per `api.powerplatform.com`, non per il Web API Dataverse: usarlo come Bearer su `/api/data/v9.2` dà 401. Per il Web API serve un token con audience dell'ambiente, ottenuto con il login dell'utente; non stampare mai il token.
- Non esiste `pac table list`; per elencare tabelle usa `modelbuilder` con filtro o FetchXML.
- Non scrivere dati, non eseguire deploy né `pac auth clear/delete` senza richiesta esplicita.

## Risposta

Riporta ambiente e tenant verificati, comandi eseguiti, tabelle lette e ciò che manca (permessi riga, ruoli). Un errore di autenticazione o policy non equivale a «nessuna tabella».
