# Integrazione di plugin e server MCP nel Control Plane

Ricerca sulle configurazioni locali di Codex e Claude Code, verificata il 23 dicembre 2026. Nel repository `standard` è il provider associato a `.agents`, mentre `claude` corrisponde a Claude Code. La specifica MCP definisce il protocollo di comunicazione con il server. Ogni client decide dove leggere la propria configurazione ([specifica MCP](https://modelcontextprotocol.io/specification/2026-07-28), [Codex MCP](https://developers.openai.com/codex/mcp), [Claude Code MCP](https://code.claude.com/docs/en/mcp)).

## 1. Percorsi di progetto supportati

Tutti i percorsi nella tabella sono relativi alla radice della repository di destinazione.

| Oggetto | Standard (Codex) | Claude Code |
| --- | --- | --- |
| Server MCP autonomi | `.codex/config.toml` (`mcp_servers`) | `.mcp.json` (`mcpServers`) |
| Plugin locale | Directory indicata dal marketplace, ad es. `plugins/<nome>/` | `.claude/skills/<nome>/` con `.claude-plugin/plugin.json` per il caricamento diretto |
| Manifest del plugin | `plugin.json` nella radice del pacchetto, oppure `.codex-plugin/plugin.json` per compatibilità | `.claude-plugin/plugin.json` nella radice del pacchetto |
| Marketplace locale | `.agents/plugins/marketplace.json` | `.claude-plugin/marketplace.json` |
| Abilitazione plugin del marketplace | `.codex/config.toml`, tabella `plugins."<nome>@<marketplace>"` | `.claude/settings.json` oppure `.claude/settings.local.json`, chiavi `extraKnownMarketplaces` e `enabledPlugins` |
| MCP incluso in un plugin | `mcp.json` nella radice del pacchetto portabile, oppure `.mcp.json` nel formato compatibile | `.mcp.json` nella radice del pacchetto, oppure `mcpServers` nel manifest |

Fonti per i percorsi e i formati: [OpenAI Config basics](https://developers.openai.com/codex/config-basic), [OpenAI Package your plugin](https://developers.openai.com/plugins/build/plugins), [Claude plugin loading](https://code.claude.com/docs/en/plugins/loading), [Claude plugin manifest](https://code.claude.com/docs/en/plugins/manifest-reference), [Claude MCP](https://code.claude.com/docs/en/mcp).

## 2. Server MCP autonomi

Entrambi i client gestiscono più server in un unico file. Per un server remoto HTTP di documentazione ipotetico, la configurazione corrispondente è questa.

**Codex — `.codex/config.toml`**

```toml
[mcp_servers.da-docs]
url = "https://docs.example.com/mcp"
bearer_token_env_var = "DA_DOCS_TOKEN"
```

**Claude — `.mcp.json`**

```json
{
  "mcpServers": {
    "da-docs": {
      "type": "http",
      "url": "https://docs.example.com/mcp",
      "headers": {"Authorization": "Bearer ${DA_DOCS_TOKEN}"}
    }
  }
}
```

Per un processo locale (`stdio`), Codex supporta `command`, `args`, `env` ed `env_vars`. Claude usa `type: "stdio"`, `command`, `args`, `env`. Il pacchetto eseguibile o il servizio remoto deve essere disponibile per il client. Le credenziali possono essere fornite tramite variabili d'ambiente o tramite autenticazione supportata dal singolo client. [OpenAI MCP](https://developers.openai.com/codex/mcp), [Claude MCP](https://code.claude.com/docs/en/mcp).

Codex carica la configurazione di repository solo nei progetti fidati. Il file utente è `~/.codex/config.toml`. Claude conserva invece le configurazioni MCP personali e locali a un progetto in `~/.claude.json`; il file `.mcp.json` rappresenta lo scope condiviso di progetto. Per i server di progetto Claude chiede normalmente un'approvazione nella sessione interattiva. L'approvazione e l'autenticazione rimangono operazioni di competenza del client. [Codex Config basics](https://developers.openai.com/codex/config-basic), [Claude MCP installation scopes](https://code.claude.com/docs/en/mcp#project-scope).

Non emerge dalla documentazione dei due client un meccanismo che legga automaticamente file MCP indipendenti in `.agents/mcp/`, `.agents/mcps/`, `.claude/mcp/` o `.claude/mcps/`. Queste directory possono servire come organizzazione interna del Control Plane; occorre comunque comporre i file nelle posizioni native.

## 3. Plugin

Un plugin aggrega contenuti, configurazioni MCP e, a seconda del client, altri componenti. Separare le entry plugin dalle entry MCP nel catalogo permette di selezionare un server singolarmente oppure un pacchetto di strumenti e workflow. Se il plugin include già il server, evitare la distribuzione contemporanea di una definizione MCP equivalente quando il risultato sarebbe duplicato.

Esiste una specifica aperta chiamata Agent Plugins, attualmente alla versione 1.1.0, che stabilisce la struttura interna di un pacchetto (`plugin.json`, `skills/`, `mcp.json`, eventuali hook). La specifica lascia ai client la scelta delle directory di installazione e dei meccanismi di distribuzione. L'elenco ufficiale dei client compatibili comprende Codex, VS Code, Copilot e Cursor, mentre Claude Code non vi compare. Per il pacchetto portabile, `mcp.json` usa `type: "streamable-http"` per il transport HTTP moderno; Claude usa invece `type: "http"` nella configurazione nativa `.mcp.json`. Anche il riferimento alle credenziali è specifico del client, perché lo schema portabile non prevede credenziali negli header o espansione di variabili negli header. [Specifica Agent Plugins](https://agent-plugins.org/specification), [Client compatibili](https://agent-plugins.org/compatible-clients).

Il provider Standard adotta Agent Plugins come formato obbligatorio per i plugin del catalogo, con `plugin.json` e `$schema` nella radice e i componenti nelle posizioni definite dalla specifica. La versione dello schema deve essere supportata dal client (gli esempi OpenAI usano `1.0.0`). Claude Code usa il proprio formato nativo, con `.claude-plugin/plugin.json`. [OpenAI Package your plugin](https://developers.openai.com/plugins/build/plugins#plugin-structure).

### Standard / Codex

Esempio di repository locale:

```text
repo/
  .agents/
    plugins/
      marketplace.json
  .codex/
    config.toml
  plugins/
    da-review/
      plugin.json
      skills/review/SKILL.md
      mcp.json
```

Esempio di `.agents/plugins/marketplace.json`:

```json
{
  "name": "da-control-plane",
  "interface": {"displayName": "DA Control Plane"},
  "plugins": [
    {
      "name": "da-review",
      "source": {"source": "local", "path": "./plugins/da-review"},
      "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
      "category": "Productivity"
    }
  ]
}
```

`source.path` si risolve a partire dalla radice della repository. È quindi possibile scegliere anche `.agents/plugins/da-review/` come directory del pacchetto, impostando `./.agents/plugins/da-review` nel marketplace. OpenAI documenta `plugins/` alla radice come esempio di organizzazione. Il marketplace rende il pacchetto selezionabile. Per abilitarlo a livello del progetto fidato si aggiunge al file `.codex/config.toml` la tabella seguente:

```toml
[plugins."da-review@da-control-plane"]
enabled = true
```

L'app desktop installa i plugin locali in una cache sotto `~/.codex/plugins/cache/`. Il client può aggiornare i file installati durante l'aggiornamento dei marketplace; dopo variazioni al pacchetto, la procedura documentata prevede anche il riavvio dell'app. Il marketplace repo-scoped e il controllo `enabled` si applicano ai client locali supportati. [OpenAI local marketplaces and plugin enablement](https://developers.openai.com/plugins/build/plugins).

### Claude Code — caricamento diretto

La documentazione corrente consente di ospitare una directory plugin dentro `.claude/skills/`. La presenza del manifest la rende un plugin con origine `@skills-dir` senza registrazione di un marketplace. Il percorso `.claude/plugins/` della repository non è una posizione scansionata.

```text
repo/
  .claude/
    skills/
      da-review/
        .claude-plugin/plugin.json
        skills/review/SKILL.md
        .mcp.json
```

Esempio di manifest:

```json
{
  "name": "da-review",
  "version": "1.0.0",
  "description": "Workflow DA per la revisione del codice"
}
```

Questa modalità opera dopo aver dato fiducia alla cartella di progetto. I plugin vengono individuati nella `.claude/skills/` della directory primaria della sessione: partire dalla radice della repository è importante. In un worktree dell'app desktop Claude può leggere la cartella del checkout principale. Gli MCP del plugin sono soggetti ad approvazione di progetto e le policy amministrative possono limitare questa modalità. La documentazione descrive directory normali; resta da verificare la compatibilità con junction NTFS che puntano al nostro catalogo. [Claude repository plugins](https://code.claude.com/docs/en/plugins/loading#plugins-shared-through-a-repository), [Create a Claude plugin](https://code.claude.com/docs/en/plugins/create).

### Claude Code — marketplace

Per plugin esterni o distribuiti con installazione e aggiornamenti si può usare il marketplace `.claude-plugin/marketplace.json` alla radice, con `name`, `owner` e una lista `plugins`. Il campo `source` può puntare a `./plugins/da-review`. La registrazione e l'installazione sono operazioni distinte. Per esempio, da root della repository:

```powershell
claude plugin marketplace add .
claude plugin install da-review@da-control-plane --scope project
```

Le impostazioni `extraKnownMarketplaces` e `enabledPlugins` possono dichiarare le sorgenti e i plugin del progetto. Anche quando il progetto dichiara un plugin, l'installazione può richiedere un passo esplicito. La sorgente locale può essere caricata direttamente dalla directory oppure, per altre sorgenti, attraverso la cache di Claude. [Create a marketplace](https://code.claude.com/docs/en/plugins/create-marketplace), [Plugin loading reference](https://code.claude.com/docs/en/plugins/loading), [Claude settings](https://code.claude.com/docs/en/settings).

## 4. Integrazione proposta per DA Agents Control Plane

Oggi `scan_catalog()` in `controlplane/catalog.py` individua dinamicamente tutte le directory di sezione tranne `modes`. Le entry sono i figli diretti. `target_path()` mette ogni entry sotto la directory del provider (con una conversione speciale per le rules Claude). L'engine applica junction NTFS alle directory e hard link ai file, mantiene l'ownership nello stato locale ed esclude i propri percorsi da Git. In `controlplane/engine.py`, `desired_links()` produce un link per ogni coppia entry/provider e `_link_name()` vincola i percorsi gestiti a tre componenti sotto `.agents` o `.claude`. I file aggregati `.codex/config.toml` e `.mcp.json` richiedono quindi di estendere il piano e l'ownership. La UI presenta le sezioni del catalogo. Il modello di selezione e quello dei mode possono essere riutilizzati.

**Struttura suggerita nella repository del Control Plane:**

```text
catalog/
  skills/
  agents/
  instructions/
  mcp/
    da-docs.json
    da-dataverse.json
  plugins/
    da-review/
      plugin.json
      skills/review/SKILL.md
    another-plugin/
  modes/
    analyst.toml
    mvp.toml
```

Ogni JSON in `catalog/mcp/` rappresenta una definizione selezionabile con nome stabile, trasporto, URL o comando e parametri di autenticazione attraverso riferimenti a variabili. Campi specifici di un client possono essere rappresentati come override se necessario. Ogni directory in `catalog/plugins/` è un pacchetto Agent Plugins. Per Claude, il Control Plane può materializzare una versione nativa a partire dai componenti compatibili, generando il manifest Claude e, quando necessario, la configurazione MCP nativa. Eventuali plugin privi di una rappresentazione supportata dal provider sono omessi silenziosamente per quel provider, senza errori o avvisi nella UI.

Un mode può già rappresentare l'inclusione di queste entry sfruttando la struttura dei suoi riferimenti:

```toml
name = "Analyst"
mcp = ["da-docs.json"]
plugins = ["da-review/"]
```

**Materializzazione nei progetti:**

| Entry in catalog | Destinazione Standard proposta | Destinazione Claude proposta |
| --- | --- | --- |
| `mcp/da-docs.json` | Tabella `[mcp_servers.da-docs]` in `.codex/config.toml` | Chiave `da-docs` in `mcpServers` di `.mcp.json` |
| `plugins/da-review/` | Junction `.agents/plugins/da-review/` al pacchetto Agent Plugins, entry nel marketplace `.agents/plugins/marketplace.json`, configurazione del plugin in `.codex/config.toml` | Pacchetto nativo `.claude/skills/da-review/`, con `.claude-plugin/plugin.json` |

Con i due provider attivi si usano entrambi i formati nativi. Per separare i nomi del catalogo dai relativi path target, introdurre nel piano di apply una gestione specifica delle sezioni `mcp` e `plugins`. Per i plugin Claude va rilevato un conflitto fra una skill già selezionata e un plugin con lo stesso nome, dato il percorso comune.

### File aggregati e proprietà

MCP e marketplace richiedono un assemblaggio per progetto. Una singola entry non può essere collegata con hard link al file contenente tutte le entry, perché condividerebbe configurazioni fra progetti che possono avere selezioni differenti. Il modello più prudente è generare il file target quando assente e registrarlo nell'ownership locale. Se un file preesiste, un primo rilascio può mantenere il comportamento attuale di conflitto senza sovrascrittura. In seguito si può introdurre il merge delle sole chiavi gestite, conservando contenuto e impostazioni preesistenti (inclusi altri server, plugin, modello e policy). Il piano deve mostrare i path e le chiavi da modificare, l'apply deve essere idempotente e il clean deve rimuovere soltanto gli elementi posseduti dall'engine. Non usare hard link per il TOML o JSON aggregato.

Per i plugin Claude è possibile usare il flusso di link diretto quando esiste già un pacchetto nativo autonomo. Per i pacchetti Agent Plugins da adattare occorre materializzare i componenti nel formato Claude. Per Standard verificare la lettura del marketplace e delle directory collegate prima di assumere che la junction sia compatibile con il percorso di installazione e la cache. Entrambi i formati impongono limiti alla risoluzione dei file fuori dalla radice del plugin. [Claude plugin loading reference](https://code.claude.com/docs/en/plugins/loading#paths-that-escape-the-plugin-directory), [Agent Plugins package model](https://agent-plugins.org/specification#41-general-requirements).

## 5. Verifiche prima dell'implementazione

- Creare un piccolo progetto Git locale, selezionare due server MCP indipendenti e controllare che il file nativo di ogni provider li esponga entrambi tramite `codex mcp list` e `claude mcp list`.
- Testare un plugin con una skill semplice, prima in una directory fisica e poi in una junction NTFS verso un catalogo esterno. Verificare il marketplace in Codex (`codex plugin marketplace list` e directory plugin dell'app), e `claude plugin list` in Claude partendo dalla radice del progetto.
- Verificare ciò che accade quando si cambia il mode, si disabilita un plugin o si esegue `clean` mentre il client mantiene una copia installata. Distinguere il catalogo esposto dalla configurazione effettivamente caricata dal client.
- Testare la presenza di `.codex/config.toml`, `.mcp.json` e marketplace già configurati prima dell'apply, inclusi file tracciati da Git, e garantire che un conflitto lasci il progetto integro.

Questa ricerca descrive i client locali in uso dal Control Plane. Una sessione effettivamente ospitata in cloud usa un altro filesystem: le junction e gli hard link locali non vengono trasferiti nel clone remoto. La configurazione cloud ha meccanismi e limitazioni specifici, come documentato da [Claude settings in cloud sessions](https://code.claude.com/docs/en/settings#settings-in-cloud-sessions) e [OpenAI plugin distribution](https://developers.openai.com/plugins/build/plugins). L'implementazione e i test di compatibilità con le versioni installate dei client sono attività successive.
