# Come condurre un'analisi di impatto (impact analysis) nello SDLC — Guida per sviluppatori junior

> Guida di apprendimento basata su fonti primarie (standard ISO/IEC/IEEE, pubblicazioni NIST, documentazione ufficiale OWASP, Microsoft, GitHub, Atlassian e specifiche di settore come SemVer, Conventional Commits, Keep a Changelog). Ogni affermazione rilevante è corredata da citazione con URL preciso e, dove utile, titolo/sezione citata.

## Indice

1. [Perché serve l'analisi di impatto](#1-perché-serve-lanalisi-di-impatto)
2. [Definizioni di riferimento e cosa NON è l'analisi di impatto](#2-definizioni-di-riferimento-e-cosa-non-è-lanalisi-di-impatto)
3. [Dove si colloca nello SDLC secondo gli standard](#3-dove-si-colloca-nello-sdlc-secondo-gli-standard)
4. [Il workflow pratico per uno sviluppatore junior](#4-il-workflow-pratico-per-uno-sviluppatore-junior)
5. [Tracciamento delle dipendenze (dependency tracing)](#5-tracciamento-delle-dipendenze-dependency-tracing)
6. [Valutazione e scoring del rischio](#6-valutazione-e-scoring-del-rischio)
7. [Stakeholder, gate di revisione e approvazione](#7-stakeholder-gate-di-revisione-e-approvazione)
8. [Strategia di test derivata dall'analisi di impatto](#8-strategia-di-test-derivata-dallanalisi-di-impatto)
9. [Tracciabilità end-to-end](#9-tracciabilità-end-to-end)
10. [Il documento di impact analysis: contenuti attesi](#10-il-documento-di-impact-analysis-contenuti-attesi)
11. [Come generare concretamente il documento](#11-come-generare-concretamente-il-documento)
12. [Template pronto all'uso](#12-template-pronto-alluso)
13. [Esempio completo (caso di studio)](#13-esempio-completo-caso-di-studio)
14. [Impact analysis vs artefatti correlati (tabella comparativa)](#14-impact-analysis-vs-artefatti-correlati-tabella-comparativa)
15. [Limiti, incertezze ed errori comuni per un junior](#15-limiti-incertezze-ed-errori-comuni-per-un-junior)
16. [Checklist rapida finale](#16-checklist-rapida-finale)
17. [Riferimenti (fonti primarie)](#17-riferimenti-fonti-primarie)

---

## 1. Perché serve l'analisi di impatto

L'analisi di impatto (in inglese *software change impact analysis*) è l'attività con cui, prima di implementare una modifica, si individuano **tutte le conseguenze dirette e indirette** che quella modifica avrà su codice, dati, interfacce, sicurezza, prestazioni, altri team e utenti finali. Non è burocrazia: è il meccanismo con cui si riducono sistematicamente tre categorie di problemi:

- **Bug introdotti dalla modifica stessa** (side effect non previsti su moduli collegati);
- **Regressioni** (rotture di funzionalità che prima funzionavano, causate da una dipendenza non individuata);
- **Incidenti di supporto/produzione** (interruzioni di servizio dovute a cambi non valutati correttamente, non testati nell'ambiente giusto o non comunicati agli stakeholder).

Il collegamento tra analisi di impatto e riduzione del rischio operativo è esplicito nella letteratura di riferimento sulla manutenzione del software: Bohner e Arnold definiscono l'impact analysis come l'attività che consiste nell'"identificare le potenziali conseguenze di un cambiamento, o stimare cosa deve essere modificato per realizzare un cambiamento" (Shawn A. Bohner, Robert S. Arnold, *Software Change Impact Analysis*, IEEE Computer Society Press, 1996) — cfr. la scheda editoriale ufficiale del volume, [Wiley — Software Change Impact Analysis](https://www.wiley.com/en-gb/Software+Change+Impact+Analysis-p-9780818673849), e il relativo studio di caso in IEEE Xplore, [Arnold & Bohner, "The impact analysis task in software maintenance: a model and a case study"](https://ieeexplore.ieee.org/document/336771). Questa definizione è quella storicamente adottata dal Software Engineering Body of Knowledge (SWEBOK) dell'IEEE Computer Society, che dedica un'intera area di conoscenza alla **Software Maintenance**, con editor dedicati alla manutenzione del software — si veda l'elenco ufficiale delle Knowledge Area e dei relativi curatori in [IEEE Computer Society — Bodies of Knowledge: Software Engineering](https://www.computer.org/education/bodies-of-knowledge/software-engineering).

Sul versante della sicurezza, il NIST rende esplicito il legame fra analisi di impatto e postura di sicurezza del sistema. Il glossario ufficiale NIST definisce la *security impact analysis* come:

> "The analysis conducted by qualified staff within an organization to determine the extent to which changes to the system affect the security posture of the system."
> — [NIST CSRC Glossary, "security impact analysis"](https://csrc.nist.gov/glossary/term/security_impact_analysis) (fonte: NIST SP 800-53 Rev. 5)

In sintesi, per un junior developer l'analisi di impatto è lo strumento che trasforma "modifico questa riga di codice" in "so esattamente cosa altro dovrò controllare, testare e comunicare prima che questa modifica arrivi in produzione".

---

## 2. Definizioni di riferimento e cosa NON è l'analisi di impatto

### 2.1 Definizione tecnica (ingegneria del software)

L'analisi di impatto del cambiamento software è il processo di **identificazione degli artefatti (codice, dati, configurazioni, documentazione, test, interfacce) che devono essere aggiunti, modificati o eliminati** per soddisfare una richiesta di cambiamento, insieme alla stima dello sforzo, del rischio e delle risorse necessarie. Questa nozione risale allo standard storico **IEEE 1219-1992 "IEEE Standard for Software Maintenance"** ([scheda IEEE Xplore](https://ieeexplore.ieee.org/document/257623)), che per primo formalizzò un modello di processo iterativo per la manutenzione del software, applicabile a prodotti di qualunque dimensione, complessità o criticità.

Lo standard IEEE 1219 è stato successivamente **superato e incorporato** in due standard congiunti ISO/IEC/IEEE tuttora vigenti:

- **ISO/IEC 14764:2006** *"Software Engineering — Software Life Cycle Processes — Maintenance"*, che descrive in dettaglio la gestione del processo di manutenzione previsto da ISO/IEC 12207, fornendo "guidance that applies to planning, execution and control, review and evaluation, and closure of the Maintenance Process" — [ISO — ISO/IEC 14764:2006](https://www.iso.org/standard/39064.html).
- **ISO/IEC/IEEE 12207:2017** *"Systems and software engineering — Software life cycle processes"*, lo standard "ombrello" che definisce tutti i processi del ciclo di vita del software, incluso quello di manutenzione — [ISO — ISO/IEC/IEEE 12207:2017](https://www.iso.org/standard/63712.html).

### 2.2 Definizione lato sicurezza/change management (NIST)

Il NIST tratta l'analisi di impatto come parte integrante del **controllo delle modifiche alla configurazione**. Il controllo **CM-4 "Impact Analyses"** del catalogo **NIST SP 800-53 Rev. 5** recita testualmente:

> "Analyze changes to the system to determine potential security and privacy impacts prior to change implementation. [...] Impact analyses include reviewing security and privacy plans, policies, and procedures to understand control requirements; reviewing system design documentation and operational procedures to understand control implementation and how specific system changes might affect the controls; reviewing the impact of changes on organizational supply chain partners with stakeholders; and determining how potential changes to a system create new risks to the privacy of individuals and the ability of implemented controls to mitigate those risks. Impact analyses also include risk assessments to understand the impact of the changes and determine if additional controls are required."
> — Testo del controllo CM-4, riprodotto integralmente in [csf.tools — NIST SP 800-53 r5 CM-4](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/); scheda ufficiale della pubblicazione: [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

Il controllo gemello **CM-3 "Configuration Change Control"** chiarisce che l'analisi di impatto è un **prerequisito per l'approvazione** del cambiamento, non un'attività successiva:

> "Review proposed configuration-controlled changes to the system and approve or disapprove such changes with explicit consideration for security and privacy impact analyses [...] Processes for managing configuration changes to systems include Configuration Control Boards or Change Advisory Boards that review and approve proposed changes."
> — [csf.tools — NIST SP 800-53 r5 CM-3](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-3/)

Questi due controlli sono operazionalizzati nella guida discorsiva **NIST SP 800-128 "Guide for Security-Focused Configuration Management of Information Systems"**, che tratta esplicitamente la *security impact analysis* come fase del processo di gestione delle configurazioni — vedi scheda ufficiale [NIST SP 800-128](https://csrc.nist.gov/pubs/sp/800/128/upd1/final).

### 2.3 Cosa NON è l'analisi di impatto (distinzioni operative)

È fondamentale che un junior distingua l'analisi di impatto da artefatti che le sono collegati ma che rispondono a domande diverse:

| Artefatto | Domanda a cui risponde | Quando si produce | Standard/fonte di riferimento |
|---|---|---|---|
| **Requisiti** | "Che cosa deve fare il sistema?" | Prima della progettazione | ISO/IEC/IEEE 29148:2018, *Requirements engineering* — [ISO 29148](https://www.iso.org/standard/72089.html) |
| **Architecture Decision Record (ADR)** | "Perché abbiamo scelto questa soluzione architetturale invece di un'alternativa?" | Al momento di una decisione architetturale significativa | [Microsoft Azure Well-Architected Framework — Maintain an ADR](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record) |
| **Analisi di impatto** | "Se applico questa modifica, che cosa si rompe, chi/cosa viene toccato, quanto rischio comporta?" | Prima di implementare/rilasciare una modifica | IEEE 1219, ISO/IEC 14764, NIST SP 800-53 CM-3/CM-4 |
| **Piano di test / test plan** | "Come verifico che la modifica funzioni e non abbia rotto nulla?" | Dopo l'analisi di impatto, prima/durante l'implementazione | ISO/IEC/IEEE 29119-1:2022, *Software testing* — [ISO 29119-1](https://www.iso.org/standard/81291.html) |
| **Change request / RFC (change management)** | "Chi autorizza questo cambiamento e con quale processo?" | Durante l'iter di approvazione | Atlassian ITSM — [Change management](https://www.atlassian.com/itsm/change-management) |
| **Release notes / changelog** | "Che cosa è cambiato in questa versione, per l'utente/il consumer?" | Al momento del rilascio | [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) |

L'analisi di impatto è quindi **l'anello di congiunzione**: usa i requisiti e l'architettura (ADR) come contesto, alimenta il piano di test e la change request con le informazioni di rischio, e i suoi esiti (cosa è stato modificato, con quali rischi) confluiscono infine nelle release notes.

---

## 3. Dove si colloca nello SDLC secondo gli standard

### 3.1 Nel ciclo di vita generale (ISO/IEC/IEEE 12207 e 15288)

**ISO/IEC/IEEE 15288:2015** *"Systems and software engineering — System life cycle processes"* stabilisce un framework comune di processi per l'intero ciclo di vita di un sistema, "applicabili a qualsiasi livello nella gerarchia della struttura di un sistema" — [ISO 15288](https://www.iso.org/standard/63711.html). **ISO/IEC/IEEE 12207:2017** applica lo stesso impianto concettuale al software, fornendo processi anche per "la definizione, il controllo e il miglioramento dei processi del ciclo di vita software all'interno di un'organizzazione o di un progetto" — [ISO 12207](https://www.iso.org/standard/63712.html). All'interno di questo framework, il **Maintenance Process** (dettagliato da ISO/IEC 14764) è il processo che governa esplicitamente le richieste di modifica e la loro analisi di impatto, dalla pianificazione alla chiusura — [ISO 14764](https://www.iso.org/standard/39064.html).

Questo significa, in pratica, che l'analisi di impatto **non è un'attività isolata di uno sprint**, ma un processo che attraversa l'intero SDLC:

1. **Richiesta/idea di cambiamento** (bug report, feature request, vulnerabilità, refactoring tecnico).
2. **Analisi di impatto** → determina portata, rischio, stakeholder, strategia di test.
3. **Approvazione/gate** (code owner, change advisory board, product owner).
4. **Implementazione** con test mirati sulla base dell'impatto rilevato.
5. **Revisione del codice** con visibilità sull'impatto dichiarato.
6. **Rilascio** con documentazione (release notes) coerente con quanto previsto.
7. **Monitoraggio post-rilascio** e, in caso di incidente, **postmortem** che retroalimenta l'accuratezza delle future analisi di impatto.

### 3.2 Nella documentazione dei requisiti (ISO/IEC/IEEE 29148 e 15289)

ISO/IEC/IEEE 29148:2018 specifica non solo i processi di ingegneria dei requisiti ma anche "i contenuti richiesti degli elementi informativi necessari" — [ISO 29148](https://www.iso.org/standard/72089.html). Il documento correlato **ISO/IEC/IEEE 15289** definisce invece lo scopo e il contenuto di *tutti* gli information item del ciclo di vita (piani, procedure, report, registrazioni) previsti da ISO/IEC/IEEE 12207:2017 e 15288:2015 — [ISO 15289](https://www.iso.org/standard/74909.html). Un documento di impact analysis, quando formalizzato, è un tipico "information item" nel senso di questo standard: un artefatto che documenta un'attività di processo (qui: l'analisi delle conseguenze di un cambiamento) e che deve avere contenuti riconoscibili e ripetibili.

### 3.3 Nel ciclo di sicurezza (Microsoft SDL, OWASP SAMM, NIST SSDF)

Sul lato sicurezza, l'analisi di impatto è parte integrante dei framework di secure SDLC:

- **Microsoft Security Development Lifecycle (SDL)** prevede tra le sue pratiche fondanti "Perform Security Design Review and Threat Modeling", da eseguire quando l'architettura è definita e da **rivedere ogni volta che cambia in modo significativo** — cfr. [Microsoft SDL Practices](https://www.microsoft.com/en-us/securityengineering/sdl/practices). Il *Microsoft Threat Modeling Tool* è descritto esplicitamente come strumento che "allows software architects to identify and mitigate potential security issues early, when they are relatively easy and cost-effective to resolve" — [Microsoft Threat Modeling Tool overview](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool).
- **OWASP SAMM (Software Assurance Maturity Model)**, nella pratica *Threat Assessment*, richiede di eseguire "a basic assessment of the application risk [...] to understand likelihood and impact of an attack" e di far evolvere questa pratica verso "standardization and enterprise-wide analysis of software-related threats" — [OWASP SAMM — Threat Assessment](https://owaspsamm.org/model/design/threat-assessment/).
- **OWASP Threat Modeling Cheat Sheet** ribadisce che il threat modeling (di cui l'analisi di impatto di sicurezza è un caso particolare) "is ideally performed early in the SDLC [...] it is not something that is performed once and never again. A threat model is something that should be maintained, updated and refined alongside the system" — [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html).
- **NIST SP 800-218 "Secure Software Development Framework (SSDF)"** codifica pratiche di sviluppo sicuro lungo l'intero ciclo di vita ([NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final)); a livello di controllo, questo si aggancia direttamente a CM-3/CM-4 quando una modifica tocca componenti che gestiscono dati sensibili o superfici esposte.
- **OWASP Top 10:2021, categoria A06 "Vulnerable and Outdated Components"** è un esempio concreto di rischio che un'analisi di impatto su una modifica alle dipendenze deve intercettare: il documento ufficiale avverte che si è vulnerabili "if you do not know the versions of all components you use" e "if software developers do not test the compatibility of updated, upgraded, or patched libraries" — [OWASP Top 10:2021 – A06](https://owasp.org/Top10/2021/A06_2021-Vulnerable_and_Outdated_Components/).

### 3.4 Nel change management operativo (ITIL/ITSM, Atlassian)

A valle dello sviluppo, l'analisi di impatto alimenta il processo di **change management** che decide se e come autorizzare il rilascio in produzione. Atlassian, fornitore di riferimento per gli strumenti ITSM (Jira Service Management), descrive il change management come la pratica che assicura che "risks are properly assessed, authorizing changes to proceed and managing a change schedule in order to maximize the number of successful service and product changes" (citando la definizione ITIL 4 di *change enablement*) — [Atlassian — Change management](https://www.atlassian.com/itsm/change-management). Nello stesso ecosistema, i cambiamenti vengono classificati in tre categorie che determinano il livello di rigore richiesto all'analisi di impatto:

> "**Standard changes** — these are low-risk, pre-authorized changes that are well understood and fully documented [...] **Normal changes** — these are changes that need to be scheduled, assessed and reviewed following a process [...] **Emergency changes** — those changes that must be implemented as soon as possible; to resolve an incident, roll back a deployment or implement a security patch [...] Emergency changes should be subject to the same testing, assessment, and authorization as normal changes, but sometimes it will be necessary to implement the change with less testing due to time constraints."
> — [Atlassian Support — What are changes?](https://support.atlassian.com/jira-service-management-cloud/docs/what-are-changes/), approfondito in [Atlassian — Change management types](https://www.atlassian.com/itsm/change-management/types)

Questa classificazione è esattamente lo strumento che un junior developer userà (in forma più o meno formale) per decidere **quanto tempo dedicare** all'analisi di impatto di una singola modifica.

---

## 4. Il workflow pratico per uno sviluppatore junior

Di seguito un flusso operativo in 8 passi, pensato per essere eseguito da un singolo sviluppatore su una modifica di dimensioni tipiche (una user story, un bugfix, un piccolo refactoring), coerente con i processi descritti da ISO/IEC 14764 e NIST CM-3/CM-4.

### Passo 1 — Inquadrare la richiesta di cambiamento

Prima di scrivere codice, rispondi per iscritto (anche solo nel ticket) a:
- Qual è il problema o la funzionalità richiesta?
- Qual è il **tipo di cambiamento**: standard (a basso rischio, ripetitivo), normale (richiede valutazione), o emergenza (hotfix)? Usa la classificazione Atlassian sopra citata come riferimento mentale — [Atlassian — Change management types](https://www.atlassian.com/itsm/change-management/types).
- Quali requisiti (user story, spec) o quali ADR esistenti sono coinvolti? (Se la modifica contraddice un ADR esistente, va aperta una nuova decisione che lo supera, non modificato quello vecchio — principio "append-only" descritto in [Microsoft Azure Well-Architected — ADR](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record): "The ADR serves as an append-only log. Don't go back and edit accepted records. If a decision changes, write a new record that supersedes the original and link the two together.")

### Passo 2 — Tracciare le dipendenze tecniche

Vedi la sezione dedicata [5. Tracciamento delle dipendenze](#5-tracciamento-delle-dipendenze-dependency-tracing). In sintesi: individua chiamanti/chiamati del codice modificato, schema dati coinvolto, contratti di API, dipendenze di libreria, e chi altro (team, servizi) consuma l'output di ciò che stai per cambiare.

### Passo 3 — Classificare la superficie di impatto

Per ogni area, chiediti esplicitamente "questa modifica la tocca? Sì/No/Da verificare":

- **Funzionale**: altre feature che condividono lo stesso modulo/servizio.
- **Dati**: schema DB, migrazioni, retrocompatibilità dei formati.
- **API/contratti**: consumer interni ed esterni (versione dell'API, breaking change secondo [SemVer](https://semver.org/): "MAJOR version when you make incompatible API changes").
- **Sicurezza**: superficie di attacco, permessi, dati sensibili (aggancio a OWASP/NIST CM-4).
- **Prestazioni**: percorsi critici, query, carico.
- **Infrastruttura/operatività**: configurazioni, feature flag, variabili d'ambiente, job pianificati.
- **UX/documentazione utente**: comportamento visibile all'utente finale.
- **Compliance/privacy**: dati personali, log, retention (aggancio a NIST CM-4 sugli impatti privacy).

### Passo 4 — Assegnare un rischio (probabilità × impatto)

Vedi [6. Valutazione e scoring del rischio](#6-valutazione-e-scoring-del-rischio). Il risultato guida quanto sarà rigoroso il resto del processo (quanti reviewer, quanti test, se serve un Change Advisory Board).

### Passo 5 — Definire la strategia di test proporzionata al rischio

Vedi [8. Strategia di test](#8-strategia-di-test-derivata-dallanalisi-di-impatto). Una modifica ad alto rischio richiede più che gli unit test dell'area toccata: richiede test di regressione mirati sui moduli dipendenti identificati al Passo 2.

### Passo 6 — Scrivere (o compilare) il documento/sezione di impact analysis

Vedi le sezioni [10](#10-il-documento-di-impact-analysis-contenuti-attesi), [11](#11-come-generare-concretamente-il-documento) e [12](#12-template-pronto-alluso).

### Passo 7 — Passare i gate di revisione appropriati al rischio

Vedi [7. Stakeholder, gate di revisione e approvazione](#7-stakeholder-gate-di-revisione-e-approvazione): CODEOWNERS, revisori umani, controlli automatici (status check), eventuale Change Advisory Board per cambi ad alto rischio.

### Passo 8 — Rilasciare, comunicare, monitorare

Aggiorna changelog/release notes ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)), monitora dopo il rilascio, e se qualcosa va storto conduci un post-incident review che retroalimenti l'accuratezza delle prossime analisi — cfr. [Atlassian — Incident postmortem](https://www.atlassian.com/incident-management/postmortem): "The findings from your postmortem should feed right back into your planning process."

---

## 5. Tracciamento delle dipendenze (dependency tracing)

Il tracciamento delle dipendenze è il cuore tecnico dell'analisi di impatto: senza di esso, ogni valutazione di rischio è una congettura. Vanno tracciate almeno quattro categorie di dipendenze.

### 5.1 Dipendenze di codice (statiche)

- **Chi chiama la funzione/classe/modulo che stai modificando?** Usa la ricerca full-text del repository, la navigazione "find references/find usages" dell'IDE, o strumenti di analisi statica.
- **Chi la funzione/classe chiama a sua volta?** (dipendenze a valle).
- Nei monorepo o architetture a più servizi, verifica se il modulo è pubblicato/consumato da altri repository.

### 5.2 Dipendenze di libreria/pacchetto (supply chain)

GitHub fornisce uno strumento nativo pensato esattamente per questo: il **dependency graph**, che "shows: Dependencies, the ecosystems and packages it depends on [e] Dependents, the repositories and packages that depend on it", incluse le informazioni su versione, licenza e vulnerabilità note — [GitHub Docs — Dependency graph](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-graph). Quando la modifica riguarda l'aggiornamento di una dipendenza, la **dependency review** integrata nelle pull request "helps you understand dependency changes and the security impact of these changes at every pull request [...] it tells you if any of the added or updated dependencies contain known vulnerabilities" — [GitHub Docs — Dependency review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review). Questo è direttamente collegato al rischio descritto da OWASP A06:2021, che segnala come ci si esponga quando "software developers do not test the compatibility of updated, upgraded, or patched libraries" — [OWASP Top 10:2021 – A06](https://owasp.org/Top10/2021/A06_2021-Vulnerable_and_Outdated_Components/).

Per stimare se un aggiornamento di dipendenza è potenzialmente "breaking", usa il numero di versione secondo **Semantic Versioning 2.0.0**: un incremento della versione MAJOR segnala che sono state introdotte "incompatible API changes", mentre MINOR e PATCH indicano rispettivamente nuove funzionalità retrocompatibili e bugfix retrocompatibili — [Semantic Versioning 2.0.0, "Summary"](https://semver.org/). Questa è un'euristica, non una garanzia: va sempre verificata leggendo il changelog della dipendenza.

### 5.3 Dipendenze di dati/contratto

- Schema del database: quali tabelle/colonne cambiano, chi altro le legge/scrive, serve una migrazione retrocompatibile (espandi-poi-contrai)?
- Contratti di API/messaggi: quali consumer (altri servizi, frontend, integrazioni partner) dipendono dal payload che stai modificando?

### 5.4 Dipendenze organizzative/di processo

- Quali **work item** (requisiti, bug, task) sono collegati alla modifica? In Azure DevOps, la pratica raccomandata è collegare branch, commit e pull request al work item di origine, così che "the pull request becomes a rich source of information and history for the code changes" — [Azure DevOps — End-to-end traceability](https://learn.microsoft.com/en-us/azure/devops/cross-service/end-to-end-traceability?view=azure-devops). Su GitHub, l'equivalente è collegare la pull request all'issue tramite parole chiave (`Closes #10`, `Fixes org/repo#100`) o manualmente dalla sidebar — [GitHub Docs — Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue).
- Quali team/persone possiedono il codice toccato? Su GitHub questo si formalizza col file **CODEOWNERS**: "Code owners are automatically requested for review when someone opens a pull request that modifies code that they own" — [GitHub Docs — About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

### 5.5 Tecniche pratiche per tracciare le dipendenze (senza tool dedicati)

Per un junior senza accesso a tool di impact analysis automatizzati, tecniche minime praticabili:
1. **Grep/ricerca testuale** del nome della funzione/endpoint/tabella nel repository e nei repository consumer noti.
2. **`git log -p` / `git blame`** sul file toccato per capire chi altro lo ha modificato di recente e perché (contesto storico delle modifiche correlate).
3. **Grafo delle chiamate** generato dall'IDE (Find Usages / Call Hierarchy).
4. **Dependency graph** della piattaforma (GitHub/Azure DevOps) per le dipendenze di pacchetto.
5. **Diagrammi architetturali esistenti** (se presenti negli ADR) per capire i confini di sistema.

---

## 6. Valutazione e scoring del rischio

### 6.1 Il principio: rischio = probabilità × impatto, con approvazione proporzionata

NIST SP 800-53 CM-4 chiarisce che l'analisi di impatto "also include risk assessments to understand the impact of the changes and determine if additional controls are required" — [csf.tools — CM-4](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/), e prevede come *control enhancement* che i cambiamenti vengano analizzati "in a separate test environment before implementation in an operational environment, looking for security and privacy impacts due to flaws, weaknesses, incompatibility, or intentional malice" (stessa fonte). Questo significa: **più alto il rischio stimato, più rigoroso deve essere l'ambiente e il livello di test prima del rilascio in produzione.**

### 6.2 Un modello di scoring semplice e praticabile

Per un junior, un modello a tre-cinque livelli è più utile di formule complesse. Esempio (ispirato alla logica impatto/urgenza usata nei sistemi ITSM):

| Dimensione | Basso | Medio | Alto |
|---|---|---|---|
| **Probabilità di effetti collaterali** | Modifica isolata, singolo file, nessuna dipendenza nota | Modifica in modulo condiviso da 2-3 altri componenti | Modifica in componente "core"/condiviso da molti moduli o servizi |
| **Impatto se qualcosa va storto** | Nessun utente finale coinvolto, ambiente interno | Funzionalità secondaria, degradazione parziale | Funzionalità critica, dati sensibili, downtime, perdita economica |
| **Reversibilità** | Rollback immediato (feature flag, revert semplice) | Rollback possibile ma con costo (migrazione dati) | Difficile o impossibile da annullare (es. migrazione irreversibile, comunicazione già inviata) |

La combinazione di questi tre assi determina la classificazione del cambiamento, che Atlassian mappa in modo pragmatico su tre tipologie operative — riepilogando la fonte già citata al §3.4:

- **Standard** → rischio basso, processo pre-approvato, automatizzabile ("as many as 70% of standard changes can be automated" — [Atlassian — Change management types](https://www.atlassian.com/itsm/change-management/types)).
- **Normal** → richiede analisi di impatto formale e, per i casi ad alto rischio, approvazione di un **Change Advisory Board (CAB)**: "Some normal changes [...] are still high-risk and may require risk assessment and approval from a change advisory board" (stessa fonte).
- **Emergency** → processo accelerato, ma comunque soggetto a test/valutazione quando possibile: "Emergency changes should be subject to the same testing, assessment, and authorization as normal changes, but sometimes it will be necessary to implement the change with less testing due to time constraints" — [Atlassian Support — What are changes?](https://support.atlassian.com/jira-service-management-cloud/docs/what-are-changes/).

### 6.3 Rischio di sicurezza come dimensione separata

Oltre al rischio funzionale/operativo, ogni modifica va valutata anche sul piano della sicurezza, seguendo la logica di OWASP SAMM *Threat Assessment*: "A basic assessment of the application risk is performed to understand likelihood and impact of an attack" — [OWASP SAMM — Threat Assessment](https://owaspsamm.org/model/design/threat-assessment/). Domande minime:
- La modifica introduce nuovi input utente non validati?
- Cambia permessi, ruoli o controlli di accesso?
- Aggiorna una dipendenza con CVE note (verificabile via dependency review — [GitHub Docs — Dependency review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review))?

### 6.4 Perché un junior non deve "fare da solo" per i cambi ad alto rischio

Il controllo NIST CM-4 specifica che l'analisi di impatto deve essere condotta da "organizational personnel with security or privacy responsibilities" che "possess the necessary skills and technical expertise" — [csf.tools — CM-4](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/). In pratica: uno sviluppatore junior può e deve **produrre la prima bozza** dell'analisi di impatto (è lui/lei che conosce meglio il dettaglio tecnico della modifica), ma per i cambiamenti classificati a rischio medio/alto la valutazione finale e l'approvazione vanno **condivise** con tech lead, security champion o, in contesti ITSM strutturati, con un Change Advisory Board.

---

## 7. Stakeholder, gate di revisione e approvazione

### 7.1 Chi coinvolgere (mappatura degli stakeholder)

| Stakeholder | Quando coinvolgerlo |
|---|---|
| **Code owner del modulo** (da file CODEOWNERS) | Sempre, se il modulo ha un owner dichiarato |
| **Tech lead / architetto** | Se la modifica tocca un ADR esistente o l'architettura |
| **Security champion / team sicurezza** | Se la superficie di impatto include autenticazione, dati sensibili, dipendenze con CVE |
| **QA/Test lead** | Se il rischio è medio/alto, per validare la strategia di test |
| **Product owner** | Se la modifica altera comportamento visibile all'utente |
| **Team downstream (altri consumer di API/dati)** | Se la modifica è un breaking change di contratto |
| **Change Advisory Board (CAB)** | Per i "normal change" ad alto rischio secondo la classificazione ITSM |

### 7.2 Gate tecnici automatizzabili

Su GitHub, i gate minimi che operazionalizzano la revisione sono:

- **Branch protection rules**: consentono di richiedere "a specific number of approving reviews before someone merges the pull request" e di richiedere che gli status check passino prima del merge — [GitHub Docs — About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
- **Pull request review**: chi rivede può scegliere tra "Comment", "Approve" o "Request changes"; se è definito un CODEOWNERS, "GitHub can automatically request review from owners when a pull request changes their code" — [GitHub Docs — Pull request reviews](https://docs.github.com/en/pull-requests/reference/pull-request-reviews).
- **Status checks**: "Status checks show whether commits meet the conditions set for a repository [...] If status checks are required for a protected branch, they must pass before the pull request can be merged" — [GitHub Docs — Status checks](https://docs.github.com/en/pull-requests/reference/status-checks). Qui si agganciano build, test automatici, scanner di sicurezza, dependency review.

Su Azure DevOps, l'equivalente concettuale è la tracciabilità nativa tra work item, branch, commit, pull request e build/release, che rende visibile "the audit trail of how the work was done or how a bug was fixed" — [Azure DevOps — End-to-end traceability](https://learn.microsoft.com/en-us/azure/devops/cross-service/end-to-end-traceability?view=azure-devops).

### 7.3 Definizione di "fatto" come gate di qualità

Nel contesto Agile/Scrum, un gate spesso trascurato dai junior è la **Definizione di Fatto (Definition of Done)**. Lo Scrum Guide ufficiale la inquadra all'interno del pilastro della trasparenza, che consente decisioni informate: "important decisions are based on the perceived state of its [...] formal artifacts. Artifacts that have low transparency can lead to decisions that diminish value and increase risk" — [Scrum Guide (novembre 2020)](https://scrumguides.org/scrum-guide.html). Una Definition of Done ben scritta dovrebbe includere esplicitamente "l'analisi di impatto è stata effettuata e comunicata" come criterio di completamento per le modifiche a rischio medio/alto.

---

## 8. Strategia di test derivata dall'analisi di impatto

### 8.1 Perché il test plan segue l'analisi di impatto e non viceversa

Lo standard **ISO/IEC/IEEE 29119-1:2022** *"Software and systems engineering — Software testing — Part 1: General concepts"* ([ISO 29119-1](https://www.iso.org/standard/81291.html)) tratta il test come un processo di riduzione del rischio guidato da un'analisi preliminare delle aree critiche. Nella pratica, ciò significa che i risultati del tracciamento delle dipendenze (§5) e dello scoring del rischio (§6) devono determinare:

1. **Cosa testare oltre alla funzionalità nuova**: i moduli identificati come dipendenti nel tracciamento delle dipendenze richiedono test di **regressione mirata**, non un ri-test generico dell'intera applicazione.
2. **Quanto testare**: la profondità (solo unit test vs. unit + integration + end-to-end + exploratory) è proporzionale al livello di rischio assegnato al cambiamento.
3. **Dove testare**: per i cambiamenti a rischio medio/alto, NIST SP 800-53 CM-4 raccomanda esplicitamente di "analyze changes to the system in a separate test environment before implementation in an operational environment" — [csf.tools — CM-4](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/), e come verifica successiva di "verify that the impacted controls are implemented correctly, operating as intended, and producing the desired outcome" (stessa fonte, control enhancement).
4. **Test di sicurezza**: se la superficie di impatto include componenti aggiornati/dipendenze, la **dependency review** di GitHub segnala automaticamente le vulnerabilità note nei nuovi pacchetti prima del merge — [GitHub Docs — Dependency review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review).

### 8.2 Collegamento test → requisito (traceability di qualità)

Azure Pipelines definisce la **requirements traceability** come "the ability to relate and document two or more phases of a development process, which can then be traced both forward or backward from its origin [...] A fundamental aspect of requirements traceability is association of the requirements to test cases, bugs, and code changes" — [Azure Pipelines — Requirements traceability](https://learn.microsoft.com/en-us/azure/devops/pipelines/test/requirements-traceability?view=azure-devops). Concretamente: ogni test aggiunto o modificato a seguito dell'analisi di impatto va collegato al work item/requisito/issue di origine, così che in futuro sia possibile rispondere alla domanda "questo requisito è coperto da test?" e "questa modifica ha aggiornato i test dei moduli impattati?".

### 8.3 Checklist minima di test per rischio

| Livello di rischio | Test minimi richiesti |
|---|---|
| Basso | Unit test dell'area modificata |
| Medio | Unit test + test di integrazione dei moduli dipendenti identificati + revisione manuale mirata |
| Alto | Unit + integrazione + end-to-end sui flussi critici + test in ambiente separato pre-produzione + eventuale test di carico/sicurezza + piano di rollback verificato |

---

## 9. Tracciabilità end-to-end

La tracciabilità è ciò che rende **verificabile** un'analisi di impatto dopo il fatto (audit, incident review, onboarding di nuovi membri del team). Le piattaforme di sviluppo offrono meccanismi nativi:

- **Azure DevOps**: "Azure DevOps supports end-to-end traceability by linking various objects in your development process, such as work items, branches, commits, pull requests, builds, and releases [...] The link types used for Git repositories are Build, Found in build, Integrated in build, Branch, Commit, Pull Request, and Integrated in release stage" — [Azure DevOps — End-to-end traceability](https://learn.microsoft.com/en-us/azure/devops/cross-service/end-to-end-traceability?view=azure-devops). I collegamenti si gestiscono anche manualmente dal work item — [Azure Boards — Link work items to objects](https://learn.microsoft.com/en-us/azure/devops/boards/backlogs/add-link?view=azure-devops).
- **GitHub**: collegamento pull request ↔ issue tramite parole chiave o manualmente ([Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)), proprietà del codice tramite CODEOWNERS, stato delle verifiche tramite status check, e provenienza del rilascio tramite tag/release collegati ai commit — [About releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases): "Releases are based on Git tags, which mark a specific point in your repository's history."

### 9.1 Perché la tracciabilità riduce gli incidenti di supporto

Quando un incidente si verifica, la prima domanda del team di supporto è "che cosa è cambiato di recente in quest'area?". Una tracciabilità solida (work item → branch → commit → PR → build → release) permette di rispondere in minuti anziché ore, ed è esattamente il meccanismo per cui, secondo la documentazione Microsoft, "your team can see the audit trail of how the work was done or how a bug was fixed by looking at the changes in the code base" — [Azure DevOps — End-to-end traceability](https://learn.microsoft.com/en-us/azure/devops/cross-service/end-to-end-traceability?view=azure-devops).

### 9.2 Convenzioni che rafforzano la tracciabilità semantica

- **Conventional Commits 1.0.0**: struttura i messaggi di commit con un `type` (feat, fix, ecc.) e un footer `BREAKING CHANGE:` esplicito quando un commit introduce un cambiamento incompatibile — [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/). Questo rende automaticamente ricercabile "quali commit hanno introdotto breaking change" in tutta la storia del repository.
- **Semantic Versioning 2.0.0**: comunica nel numero di versione la natura del cambiamento (patch/minor/major) — [SemVer 2.0.0](https://semver.org/).
- **Keep a Changelog 1.1.0**: raccomanda di categorizzare ogni voce come `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`, mantenendo "an entry for every single version" — [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).

---

## 10. Il documento di impact analysis: contenuti attesi

Sintetizzando le fonti citate (NIST CM-3/CM-4, ISO/IEC 14764, ISO/IEC/IEEE 15289 sugli information item, prassi ITSM Atlassian), il documento di analisi di impatto — anche in forma sintetica dentro un ticket o una pull request — dovrebbe contenere le seguenti sezioni minime:

1. **Identificativo e metadati**: ID del cambiamento/ticket, autore, data, versione del documento, stato (bozza/approvato).
2. **Descrizione del cambiamento**: cosa cambia e perché (collegamento al requisito/bug/issue di origine — cfr. tracciabilità §9).
3. **Classificazione del cambiamento**: standard / normal / emergency (§3.4, §6.2) e livello di rischio (§6.2).
4. **Componenti e dipendenze impattate**: elenco di moduli, servizi, API, schemi dati, job, configurazioni (esito del tracciamento §5).
5. **Impatto per dimensione**: funzionale, dati, sicurezza, prestazioni, infrastruttura, UX, compliance (§4, Passo 3), con per ciascuna un giudizio esplicito "Nessun impatto / Impatto da verificare / Impatto confermato — dettaglio".
6. **Stakeholder da coinvolgere e stato dell'approvazione**: chi deve rivedere/approvare (§7) e relativo stato.
7. **Strategia di test**: quali test nuovi/aggiornati, in quale ambiente, con quale copertura dei moduli dipendenti (§8).
8. **Piano di rollback/mitigazione**: come si annulla il cambiamento se qualcosa va storto (feature flag, revert, migrazione inversa).
9. **Comunicazione**: chi va informato al rilascio (release notes, changelog, avviso ai team downstream).
10. **Esiti/monitoraggio post-rilascio**: metriche o alert da osservare dopo il rilascio, ed eventuale collegamento a un post-incident review se qualcosa emerge (§4, Passo 8).

Questa struttura rispecchia lo spirito di ISO/IEC/IEEE 15289, che richiede agli information item di avere "purpose and content" chiaramente definiti e ripetibili — [ISO 15289](https://www.iso.org/standard/74909.html) — e la logica di NIST CM-4, che elenca esplicitamente le componenti dell'analisi (revisione di piani/policy, revisione della progettazione, impatto sulla supply chain, valutazione del rischio) — [csf.tools — CM-4](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/).

---

## 11. Come generare concretamente il documento

Un junior developer ha, in ordine crescente di automazione, tre modalità per produrre questo artefatto:

### 11.1 Manuale (sempre disponibile, punto di partenza consigliato)

- Compila il [template Markdown](#12-template-pronto-alluso) direttamente nella descrizione della pull request o come commento/sezione dell'issue/ticket. Questo massimizza la vicinanza tra analisi e codice e sfrutta la tracciabilità nativa PR↔issue di GitHub — [Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue).
- In alternativa, usa un **template Confluence per decisioni/analisi**: Atlassian offre un template nativo di "Decision" pensato per raccogliere opzioni, pro/contro e costi stimati, riutilizzabile per documentare l'impatto di scelte tecniche — [Atlassian Confluence — Decision template](https://www.atlassian.com/software/confluence/templates/decision).
- Per i cambi architetturali, produci/aggiorna un ADR seguendo la struttura raccomandata (contesto, opzioni valutate, decisione, conseguenze, stato) — [Microsoft Azure Well-Architected — ADR](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record); l'analisi di impatto referenzia l'ADR, non lo sostituisce.

### 11.2 Semi-automatizzata (template + strumenti della piattaforma)

- **Template di pull request/issue**: crea un file `.github/PULL_REQUEST_TEMPLATE.md` (GitHub) o un modello di work item (Azure Boards) con le sezioni del §10 già precompilate come checklist, così che compilarle diventi parte naturale del flusso di lavoro invece di un passo extra.
- **Dependency graph e dependency review** per la sezione "componenti e dipendenze impattate" quando la modifica coinvolge pacchetti esterni — [GitHub Docs — Dependency graph](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-graph), [Dependency review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review).
- **Requirements traceability di Azure Pipelines** per collegare automaticamente test-case, bug e requisiti nella sezione "strategia di test" — [Azure Pipelines — Requirements traceability](https://learn.microsoft.com/en-us/azure/devops/pipelines/test/requirements-traceability?view=azure-devops).
- **CODEOWNERS** per popolare automaticamente la sezione "stakeholder da coinvolgere" con i reviewer richiesti — [GitHub Docs — About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

### 11.3 Automatizzata in CI/CD (per team più maturi)

- **Status check obbligatori** che bloccano il merge finché build, test e dependency review non passano — [GitHub Docs — Status checks](https://docs.github.com/en/pull-requests/reference/status-checks), [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
- **Generazione automatica delle release notes** da GitHub a partire dai metadati delle pull request unite, da rifinire manualmente per gli aspetti di impatto rilevanti per l'utente finale — cfr. [GitHub Docs — About releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases): "you can automatically generate release notes from a default template, or customize your own release notes template."
- **Commit convenzionali** (`feat`, `fix`, `BREAKING CHANGE:`) come input automatico per changelog generator e per il calcolo della prossima versione secondo SemVer — [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/), [SemVer 2.0.0](https://semver.org/).

> **Raccomandazione pratica per un junior**: comincia sempre dal metodo manuale (§11.1) applicato con disciplina. L'automazione (§11.2, §11.3) è un moltiplicatore di un processo già buono, non un sostituto del ragionamento umano richiesto per identificare correttamente le dipendenze e i rischi.

---

## 12. Template pronto all'uso

Copia e adatta questo template Markdown (compatibile con la descrizione di una pull request, un ticket Jira/Azure Boards o un documento Confluence).

```markdown
# Analisi di Impatto — [Titolo breve del cambiamento]

## 1. Metadati
- ID ticket/issue di origine: 
- Autore: 
- Data: 
- Stato: Bozza / In revisione / Approvata
- Tipo di cambiamento: Standard / Normal / Emergency
- Livello di rischio stimato: Basso / Medio / Alto

## 2. Descrizione del cambiamento
(Cosa cambia, perché, collegamento al requisito/bug di origine)

## 3. Componenti e dipendenze impattate
| Componente/servizio | Tipo di dipendenza | Note |
|---|---|---|
|  | codice / dati / API / libreria / infrastruttura |  |

## 4. Impatto per dimensione
| Dimensione | Impatto? | Dettaglio |
|---|---|---|
| Funzionale | Nessuno / Da verificare / Confermato |  |
| Dati | | |
| Sicurezza | | |
| Prestazioni | | |
| Infrastruttura/operatività | | |
| UX / utente finale | | |
| Compliance / privacy | | |

## 5. Stakeholder e approvazioni
| Stakeholder | Necessario? | Stato |
|---|---|---|
| Code owner | | |
| Tech lead / architetto | | |
| Security | | |
| QA | | |
| Product owner | | |
| Team downstream | | |
| Change Advisory Board | | |

## 6. Strategia di test
- Unit test: 
- Test di regressione sui moduli dipendenti: 
- Test di integrazione/end-to-end: 
- Ambiente di test dedicato necessario? Sì/No — quale
- Test di sicurezza/dipendenze: 

## 7. Piano di rollback
(Come si annulla la modifica: revert, feature flag, migrazione inversa)

## 8. Comunicazione
- Release notes / changelog aggiornati? 
- Team/utenti da informare: 

## 9. Monitoraggio post-rilascio
- Metriche/alert da osservare: 
- Collegamento a eventuale post-incident review: 
```

---

## 13. Esempio completo (caso di studio)

**Scenario**: in un e-commerce, si deve modificare la funzione di calcolo dello sconto per aggiungere un nuovo tipo di coupon (percentuale + tetto massimo). La funzione `calculateDiscount()` è usata sia dal checkout web sia da un job batch notturno che ricalcola gli ordini in sospeso.

```markdown
# Analisi di Impatto — Aggiunta coupon con tetto massimo

## 1. Metadati
- ID ticket: PROJ-482
- Autore: M. Rossi (junior developer)
- Data: 2026-01-15
- Stato: In revisione
- Tipo di cambiamento: Normal
- Livello di rischio stimato: Medio (componente condiviso da due flussi, nessun dato finanziario irreversibile toccato direttamente ma impatto su importi addebitati)

## 2. Descrizione del cambiamento
Estendere `calculateDiscount()` per supportare coupon "percentuale con tetto massimo" (es. 20% di sconto, massimo 50€). Richiesto da PROJ-470 (nuova campagna marketing).

## 3. Componenti e dipendenze impattate
| Componente/servizio | Tipo di dipendenza | Note |
|---|---|---|
| `checkout-service` | codice (chiamante diretto) | Calcola il totale carrello in tempo reale |
| `batch-order-recalc` (job notturno) | codice (chiamante diretto) | Ricalcola ordini in stato "pending" |
| Tabella `coupons` | dati | Nuova colonna `max_discount_amount` (nullable, retrocompatibile) |
| `order-export` (servizio downstream, team Finance) | dati/contratto | Legge il campo `discount_amount` dell'ordine: verificare che il nuovo tetto non generi valori inattesi nel report |

## 4. Impatto per dimensione
| Dimensione | Impatto? | Dettaglio |
|---|---|---|
| Funzionale | Confermato | Nuova logica di calcolo condivisa da checkout e job batch |
| Dati | Confermato | Nuova colonna nullable → retrocompatibile, nessuna migrazione distruttiva |
| Sicurezza | Nessuno | Nessun nuovo input utente non validato, nessun cambio di permessi |
| Prestazioni | Da verificare | Il job batch elabora ~50k ordini/notte: verificare che il nuovo calcolo non aumenti sensibilmente il tempo di esecuzione |
| Infrastruttura | Nessuno | Nessuna nuova configurazione/variabile d'ambiente |
| UX | Confermato | Il frontend checkout deve mostrare il nuovo tipo di sconto |
| Compliance | Nessuno | Nessun dato personale aggiuntivo trattato |

## 5. Stakeholder e approvazioni
| Stakeholder | Necessario? | Stato |
|---|---|---|
| Code owner `checkout-service` (CODEOWNERS) | Sì | Approvato |
| Tech lead | Sì (rischio medio) | In revisione |
| Team Finance (owner di `order-export`) | Sì (dipendenza a valle) | Notificato, in attesa di conferma |
| QA | Sì | Test di regressione pianificati |
| Change Advisory Board | No (non è "high-risk" secondo policy interna) | N/A |

## 6. Strategia di test
- Unit test: nuova logica di calcolo con tetto massimo, casi limite (tetto = 0, tetto > importo scontabile).
- Regressione: suite esistente di `checkout-service` e di `batch-order-recalc` (entrambi identificati come dipendenti diretti).
- Integrazione: test end-to-end del checkout con il nuovo tipo di coupon in ambiente di staging.
- Performance: misurare il tempo di esecuzione del job batch su un sottoinsieme di dati rappresentativo prima del rilascio.

## 7. Piano di rollback
Feature flag `new-coupon-cap-enabled`: disattivabile immediatamente senza rollback di codice. La colonna `max_discount_amount` resta nullable e innocua se il flag è disattivato.

## 8. Comunicazione
- Changelog aggiornato secondo formato Keep a Changelog, sezione `Added`.
- Team Finance informato via canale dedicato prima del rilascio.

## 9. Monitoraggio post-rilascio
- Alert su tempo di esecuzione del job batch (soglia +15% rispetto alla baseline).
- Dashboard errori checkout monitorata per 48h dopo il rilascio.
- Se emergono anomalie: aprire post-incident review collegato a PROJ-482.
```

Questo esempio mostra concretamente come le sezioni del template (§12) derivino dal workflow (§4), dal tracciamento delle dipendenze (§5) e dallo scoring del rischio (§6) descritti nelle sezioni precedenti.

---

## 14. Impact analysis vs artefatti correlati (tabella comparativa)

| Aspetto | Analisi di impatto | Requisiti (ISO 29148) | ADR | Test plan (ISO 29119) | Release notes / changelog |
|---|---|---|---|---|---|
| **Domanda principale** | Cosa si rompe/rischia se applico questo cambiamento? | Cosa deve fare il sistema? | Perché abbiamo scelto questa soluzione? | Come verifico correttezza e assenza di regressioni? | Cosa è cambiato per l'utente/consumer? |
| **Momento tipico** | Prima dell'implementazione, aggiornata durante | Prima della progettazione | Al momento della decisione, append-only | Dopo l'analisi di impatto | Al rilascio |
| **Owner tipico** | Sviluppatore + tech lead/security se rischio medio-alto | Product owner/analista | Architetto/tech lead | QA/sviluppatore | Sviluppatore/release manager |
| **Fonte normativa primaria** | IEEE 1219; ISO/IEC 14764; NIST SP 800-53 CM-3/CM-4 | ISO/IEC/IEEE 29148:2018 | Prassi documentata (es. Microsoft Azure WAF) | ISO/IEC/IEEE 29119-1:2022 | Keep a Changelog 1.1.0 |
| **Esito principale** | Elenco di componenti/rischi impattati + strategia di test/rollback | Specifica di ciò che va costruito | Registro delle decisioni con contesto/conseguenze | Casi di test tracciati ai requisiti | Elenco leggibile delle modifiche per versione |

---

## 15. Limiti, incertezze ed errori comuni per un junior

### 15.1 Limiti intrinseci dell'analisi di impatto

- **Non è mai completa al 100%**: anche seguendo scrupolosamente il tracciamento delle dipendenze (§5), le dipendenze *implicite* (comportamenti non documentati su cui altri moduli fanno affidamento, timing, ordine di esecuzione) possono sfuggire. È un limite riconosciuto dalla letteratura fondativa sull'impact analysis (Bohner & Arnold, 1996), che tratta esplicitamente le tecniche di analisi delle dipendenze e di traceability come strumenti per **ridurre**, non eliminare, l'incertezza — cfr. [Wiley — Software Change Impact Analysis](https://www.wiley.com/en-gb/Software+Change+Impact+Analysis-p-9780818673849).
- **Qualità dipende dalla qualità della tracciabilità esistente**: se il codice non ha test, se i work item non sono collegati ai commit, se non esiste un CODEOWNERS aggiornato, l'analisi di impatto sarà necessariamente più debole, indipendentemente da quanto tempo vi si dedica.
- **Non sostituisce il judgement umano**: gli strumenti (dependency graph, dependency review, status check) supportano ma non automatizzano la valutazione del rischio — la scelta di quanto rigore applicare resta una decisione umana, in linea con quanto NIST CM-4 richiede in termini di competenza dello staff che esegue l'analisi ("possess the necessary skills and technical expertise") — [csf.tools — CM-4](https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/).

### 15.2 Errori comuni di un junior developer

1. **Confondere "ho scritto i test" con "ho fatto l'analisi di impatto"**: i test verificano che il codice nuovo funzioni; l'analisi di impatto identifica *quali altri test* servono, prima ancora di scriverli.
2. **Limitare l'analisi al proprio repository**, ignorando i consumer esterni (altri servizi, team downstream, integrazioni partner) — vedi §5.4 e l'esempio del team Finance al §13.
3. **Sottovalutare gli aggiornamenti di dipendenza** come "a basso rischio per definizione": OWASP A06:2021 ricorda esplicitamente che l'assenza di test di compatibilità sulle librerie aggiornate è essa stessa una fonte di vulnerabilità/regressione — [OWASP Top 10:2021 – A06](https://owasp.org/Top10/2021/A06_2021-Vulnerable_and_Outdated_Components/).
4. **Scrivere l'analisi di impatto a posteriori**, dopo aver già implementato la modifica: perde la sua funzione principale, che è guidare le decisioni di design, test e comunicazione *prima* che i costi di correzione aumentino, come sottolineato per il threat modeling dall'OWASP Cheat Sheet: farlo presto è "far more efficient than having to identify and resolve security flaws after a system is in production" — [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) (principio generalizzabile all'analisi di impatto).
5. **Trattare ogni cambiamento con lo stesso livello di rigore**: sia NIST sia Atlassian sconsigliano l'approccio "one size fits all", raccomandando di calibrare l'analisi (e l'approvazione) sul rischio reale — [Atlassian — Change management types](https://www.atlassian.com/itsm/change-management/types): "We advocate dropping the 'one size fits all' approach, and treating each change differently based on risk assessment."
6. **Non aggiornare l'analisi quando la modifica cambia in corso d'opera** (scope creep): l'analisi di impatto è un documento vivo fino al rilascio, non un artefatto "scrivi una volta e dimentica".
7. **Ignorare il feedback loop post-incidente**: se un'analisi di impatto non ha previsto un problema che poi si è verificato, il postmortem blameless è lo strumento per capire *perché* è sfuggito e migliorare il processo, non per attribuire colpe — [Atlassian — Incident postmortem](https://www.atlassian.com/incident-management/postmortem): "It's blameless by design: the goal is to understand the system and the sequence of events, not to find someone at fault."

### 15.3 Incertezza residua da comunicare esplicitamente

Un'analisi di impatto matura **dichiara i propri limiti**, invece di presentarsi come esaustiva. Buone pratiche minime:
- Segnalare esplicitamente le aree marcate "Da verificare" invece di forzarle a "Nessun impatto" per mancanza di tempo.
- Indicare il livello di confidenza della stima (alto/medio/basso), specialmente per sistemi legacy poco documentati o poco coperti da test.
- Collegare sempre l'analisi al piano di rollback: l'incertezza residua si compensa con la capacità di annullare rapidamente l'effetto, non necessariamente con la certezza previsionale assoluta.

---

## 16. Checklist rapida finale

- [ ] Ho collegato il cambiamento al ticket/requisito di origine (tracciabilità).
- [ ] Ho tracciato le dipendenze di codice, dati, API e librerie coinvolte.
- [ ] Ho classificato il tipo di cambiamento (standard/normal/emergency) e stimato il rischio.
- [ ] Ho valutato l'impatto per ciascuna dimensione (funzionale, dati, sicurezza, prestazioni, infrastruttura, UX, compliance).
- [ ] Ho identificato gli stakeholder da coinvolgere (CODEOWNERS, security, QA, team downstream, eventuale CAB).
- [ ] Ho definito una strategia di test proporzionata al rischio, inclusi i moduli dipendenti.
- [ ] Ho un piano di rollback verificato.
- [ ] Ho aggiornato/pianificato changelog e comunicazione ai team coinvolti.
- [ ] Ho definito cosa monitorare dopo il rilascio.
- [ ] Ho dichiarato esplicitamente le aree di incertezza residua.

---

## 17. Riferimenti (fonti primarie)

**Standard e vocabolario**
- IEEE 1219-1992, *IEEE Standard for Software Maintenance* — https://ieeexplore.ieee.org/document/257623
- Shawn A. Bohner, Robert S. Arnold, *Software Change Impact Analysis*, IEEE Computer Society Press, 1996 — https://www.wiley.com/en-gb/Software+Change+Impact+Analysis-p-9780818673849
- R.S. Arnold, S.A. Bohner, "The impact analysis task in software maintenance: a model and a case study" — https://ieeexplore.ieee.org/document/336771
- ISO/IEC 14764:2006, *Software Engineering — Software Life Cycle Processes — Maintenance* — https://www.iso.org/standard/39064.html
- ISO/IEC/IEEE 12207:2017, *Systems and software engineering — Software life cycle processes* — https://www.iso.org/standard/63712.html
- ISO/IEC/IEEE 15288:2015, *Systems and software engineering — System life cycle processes* — https://www.iso.org/standard/63711.html
- ISO/IEC/IEEE 29148:2018, *Systems and software engineering — Life cycle processes — Requirements engineering* — https://www.iso.org/standard/72089.html
- ISO/IEC/IEEE 15289, *Systems and software engineering — Content of life-cycle information items (documentation)* — https://www.iso.org/standard/74909.html
- ISO/IEC/IEEE 29119-1:2022, *Software and systems engineering — Software testing — Part 1: General concepts* — https://www.iso.org/standard/81291.html
- IEEE Computer Society, *Bodies of Knowledge: Software Engineering* (SWEBOK, Knowledge Area "Software Maintenance") — https://www.computer.org/education/bodies-of-knowledge/software-engineering

**NIST**
- NIST CSRC Glossary, "security impact analysis" — https://csrc.nist.gov/glossary/term/security_impact_analysis
- NIST SP 800-53 Rev. 5, controllo CM-4 "Impact Analyses" (testo integrale) — https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-4/ (pubblicazione ufficiale: https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- NIST SP 800-53 Rev. 5, controllo CM-3 "Configuration Change Control" (testo integrale) — https://csf.tools/reference/nist-sp-800-53/r5/cm/cm-3/
- NIST SP 800-128, *Guide for Security-Focused Configuration Management of Information Systems* — https://csrc.nist.gov/pubs/sp/800/128/upd1/final
- NIST SP 800-218, *Secure Software Development Framework (SSDF)* — https://csrc.nist.gov/pubs/sp/800/218/final

**OWASP**
- OWASP SAMM — https://owaspsamm.org/model/design/threat-assessment/
- OWASP Cheat Sheet Series, "Threat Modeling Cheat Sheet" — https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html
- OWASP Top 10:2021, "A06:2021 – Vulnerable and Outdated Components" — https://owasp.org/Top10/2021/A06_2021-Vulnerable_and_Outdated_Components/

**Microsoft**
- Microsoft Security Development Lifecycle (SDL) Practices — https://www.microsoft.com/en-us/securityengineering/sdl/practices
- Microsoft Threat Modeling Tool overview — https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool
- Azure DevOps, "End-to-end traceability" — https://learn.microsoft.com/en-us/azure/devops/cross-service/end-to-end-traceability?view=azure-devops
- Azure Boards, "Link work items to objects" — https://learn.microsoft.com/en-us/azure/devops/boards/backlogs/add-link?view=azure-devops
- Azure Pipelines, "Requirements traceability" — https://learn.microsoft.com/en-us/azure/devops/pipelines/test/requirements-traceability?view=azure-devops
- Azure Well-Architected Framework, "Maintain an architecture decision record (ADR)" — https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record

**GitHub**
- "Linking a pull request to an issue" — https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue
- "About code owners" — https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
- "About protected branches" — https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
- "Pull request reviews" — https://docs.github.com/en/pull-requests/reference/pull-request-reviews
- "Status checks" — https://docs.github.com/en/pull-requests/reference/status-checks
- "Dependency graph" — https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-graph
- "Dependency review" — https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review
- "About releases" — https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases

**Atlassian**
- "Change management" (ITSM) — https://www.atlassian.com/itsm/change-management
- "Change management types" — https://www.atlassian.com/itsm/change-management/types
- "What are changes?" (Jira Service Management) — https://support.atlassian.com/jira-service-management-cloud/docs/what-are-changes/
- "Best practices for change management" — https://support.atlassian.com/jira-service-management-cloud/docs/best-practices-for-change-management/
- Confluence, template "Decision" — https://www.atlassian.com/software/confluence/templates/decision
- "Incident postmortem" — https://www.atlassian.com/incident-management/postmortem

**Agile/DevOps e specifiche di settore (first-party)**
- Scrum Guide (novembre 2020) — https://scrumguides.org/scrum-guide.html
- Semantic Versioning 2.0.0 — https://semver.org/
- Keep a Changelog 1.1.0 — https://keepachangelog.com/en/1.1.0/
- Conventional Commits 1.0.0 — https://www.conventionalcommits.org/en/v1.0.0/

---

*Documento generato come guida di apprendimento il 24 settembre 2026; le citazioni ISO/IEC/IEEE riportano lo scopo pubblico (abstract) reso disponibile gratuitamente da ISO, poiché il testo integrale degli standard ISO/IEC/IEEE è a pagamento. I testi dei controlli NIST SP 800-53 sono riprodotti integralmente da csf.tools, un mirror di consultazione ampiamente usato per il testo dei controlli; la fonte normativa ufficiale resta la pubblicazione NIST SP 800-53 Rev. 5 linkata sopra.*
