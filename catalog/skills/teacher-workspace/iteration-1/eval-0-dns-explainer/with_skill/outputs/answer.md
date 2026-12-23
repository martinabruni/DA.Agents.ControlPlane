# DNS: cosa succede quando apri un sito

## L’idea di base

Quando vuoi visitare un sito, di solito scrivi un **nome** facile da ricordare, per esempio `www.example.com`. I computer, però, per comunicare devono sapere a quale **indirizzo IP** inviare i dati, per esempio `93.184.216.34` (un indirizzo IPv4). Il **DNS** (*Domain Name System*, «sistema dei nomi di dominio») è il servizio distribuito che permette di trovare le informazioni associate a un nome, spesso proprio l’indirizzo IP da contattare.

Un’analogia utile è la rubrica del telefono: cerchi il nome di una persona per trovare il suo numero. Ma il DNS non è una singola rubrica centrale: è un sistema gerarchico di server e archivi, suddiviso fra molte organizzazioni. Inoltre può contenere diversi tipi di informazioni, non solo indirizzi IP.

## Un esempio: apri `https://www.example.com/guida`

Il browser separa le parti dell’indirizzo (detto **URL**): `https` indica il protocollo sicuro da usare; `www.example.com` è il **nome host** da raggiungere; `/guida` indica una risorsa del sito. Per trovare l’host, il browser avvia, direttamente o tramite il sistema operativo, una ricerca DNS.

In genere succede quanto segue:

1. **Si controllano le cache.** Il browser, il sistema operativo o una rete locale potrebbero avere già una risposta recente. Una **cache** è una copia temporanea dei dati, conservata per evitare di ripetere una ricerca. Se la risposta è ancora valida, si può riutilizzare subito.
2. **Il dispositivo interroga un resolver.** Se non trova una risposta valida, il dispositivo invia la richiesta a un **resolver DNS ricorsivo**: un server che si occupa di cercare la risposta per conto del dispositivo. Spesso è gestito dal fornitore Internet, dall’azienda o dal router; si può anche configurare un altro servizio DNS. Il piccolo componente del dispositivo che inoltra le richieste è spesso chiamato **stub resolver**.
3. **Il resolver consulta la gerarchia DNS, se necessario.** Per trovare un nome che non ha in cache, il resolver parte dai server DNS **root** (radice), poi segue i riferimenti verso server sempre più specifici. Per `www.example.com`, in modo semplificato:
   - un server root indica a quali server rivolgersi per il dominio di primo livello `.com`;
   - un server di `.com` indica i **nameserver** responsabili di `example.com`;
   - un **server DNS autorevole** per `example.com` fornisce la risposta per `www.example.com`, ad esempio un indirizzo IPv4 o IPv6.

   I server root e quelli del dominio `.com` normalmente non restituiscono l’indirizzo finale del sito: indicano il passo successivo. Il resolver segue questi riferimenti, chiamati **referral**. È una ricerca **iterativa** dal punto di vista del resolver (ogni server gli indica dove proseguire), anche se la richiesta del dispositivo al resolver è **ricorsiva**: il dispositivo chiede «trova tu la risposta completa».
4. **La risposta viene restituita e messa in cache.** Il resolver risponde al dispositivo e conserva spesso il risultato per un certo periodo. Anche browser e sistema operativo possono memorizzarlo.
5. **Il browser contatta il server.** Una volta ottenuto un indirizzo IP, il browser può iniziare la connessione verso quell’indirizzo. Per un URL `https`, prima di inviare la richiesta web negozia una connessione sicura con **TLS** (*Transport Layer Security*) e verifica il certificato del sito. Poi invia la richiesta HTTP per `/guida` e riceve la pagina e le sue risorse.

Quindi, il DNS aiuta a trovare **dove** contattare un host; non scarica la pagina e non rende sicura, da solo, la comunicazione con il sito.

## I termini DNS più comuni

- **Dominio:** un nome organizzato in parti separate da punti. In `www.example.com`, `com` è il dominio di primo livello (**TLD**, *Top-Level Domain*), `example` è il nome registrato sotto `.com`, e `www` è un’etichetta sotto `example.com`. Il nome completo è spesso chiamato **FQDN** (*Fully Qualified Domain Name*), anche se nell’uso quotidiano si omette il punto finale implicito.
- **Resolver ricorsivo:** il server che riceve la richiesta dal dispositivo e cerca la risposta completa. «Ricorsivo» descrive il servizio offerto al client: quest’ultimo non deve interrogare da sé tutti i server DNS.
- **Server autorevole:** il server che contiene, direttamente o tramite la propria configurazione, i dati ufficiali per una zona DNS. Una **zona** è una parte della gerarchia amministrata da un’organizzazione. «Autorevole» vuol dire che quella è la fonte configurata per i dati della zona, non che il server sia necessariamente il computer che ospita la pagina web.
- **Nameserver:** un server che fornisce informazioni DNS per una zona. I record **NS** indicano quali nameserver sono responsabili di una zona.
- **Record DNS:** una voce che associa un nome a un tipo di informazione. I tipi più frequenti sono:
  - **A:** indirizzo IPv4;
  - **AAAA:** indirizzo IPv6;
  - **CNAME:** alias che rimanda a un altro nome DNS, che dovrà essere risolto a sua volta;
  - **MX:** server che riceve la posta elettronica per un dominio;
  - **TXT:** testo usato per vari scopi, per esempio alcune verifiche e configurazioni dei servizi.
- **TTL** (*Time To Live*): il tempo, normalmente espresso in secondi, per cui una risposta può essere tenuta in cache. Scaduto il TTL, il resolver dovrà rinnovarla prima di considerarla aggiornata. Un TTL breve permette di propagare più rapidamente i cambiamenti, ma può comportare più richieste; un TTL lungo riduce le richieste, ma una risposta già in cache potrebbe restare utilizzabile più a lungo.

## Perché il DNS è distribuito e perché gli indirizzi possono cambiare

Non c’è un unico server che conosce tutti i nomi. La responsabilità viene **delegata**: la radice indirizza verso i TLD, e i TLD verso i domini gestiti da organizzazioni specifiche. Così ogni organizzazione può gestire i propri record senza aggiornare una rubrica mondiale centrale.

Inoltre, un nome non corrisponde necessariamente a un solo IP permanente. Un sito può avere più indirizzi per distribuire il traffico, migliorare la disponibilità o indirizzare gli utenti a un server vicino. Servizi **CDN** (*Content Delivery Network*) possono rispondere con server diversi a seconda della posizione, della rete o del momento. Anche il risultato in cache può differire da una risposta ottenuta più tardi.

## DNS, privacy e sicurezza: tre cose diverse

Le richieste DNS tradizionali spesso viaggiano senza cifratura: chi controlla il tratto di rete fino al resolver può potenzialmente vedere i nomi richiesti. **DoT** (*DNS over TLS*) e **DoH** (*DNS over HTTPS*) cifrano la comunicazione fra il dispositivo e il resolver. Questo protegge quel tratto, ma il resolver che riceve la richiesta può comunque vedere i nomi; non significa che tutta l’attività su Internet sia anonima.

**DNSSEC** aggiunge firme digitali che permettono di verificare l’autenticità e l’integrità di determinate risposte DNS lungo la catena di fiducia. Non cifra le richieste e non nasconde i nomi visitati. È diverso da **HTTPS/TLS**, che protegge la connessione al sito e aiuta il browser a verificare l’identità del server. In breve: DNSSEC riguarda la fiducia nei dati DNS; HTTPS riguarda la connessione web sicura.

## Se qualcosa va storto

- **NXDOMAIN:** il DNS afferma che quel nome non esiste (o non è pubblicato come nome valido).
- **SERVFAIL:** il resolver non è riuscito a completare la ricerca; può esserci un problema temporaneo di configurazione o di raggiungibilità.
- **Timeout:** nessuna risposta è arrivata in tempo, per esempio per un problema di rete o del server DNS.

Questi errori non dimostrano necessariamente che il sito sia guasto: potrebbe essere il servizio DNS o il percorso verso di esso a non funzionare. E se il nome si risolve correttamente, il sito può comunque non caricarsi per altri motivi, come un server web irraggiungibile o un problema TLS.

## In una frase

Quando inserisci un indirizzo, il DNS aiuta il dispositivo a tradurre il nome dell’host in informazioni di rete — spesso uno o più IP — usando cache e server organizzati in una gerarchia; poi il browser usa l’indirizzo trovato per stabilire la connessione e chiedere la pagina.