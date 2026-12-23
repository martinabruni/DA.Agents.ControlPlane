# Come funziona il DNS?

Il **DNS** (*Domain Name System*, sistema dei nomi di dominio) è il servizio che aiuta il tuo dispositivo a trovare il server giusto quando scrivi l’indirizzo di un sito. In pratica, traduce nomi facili da ricordare, come `www.example.com`, in indirizzi numerici chiamati **indirizzi IP**, che i computer usano per comunicare.

Un paragone: il DNS è come una rubrica. Tu cerchi il nome di una persona; la rubrica ti restituisce il numero da chiamare. Il DNS fa qualcosa di simile per i siti, anche se la risposta può cambiare e un sito può avere più server.

## Che cosa succede quando apri un sito

Immagina di digitare `https://www.example.com/negozio` nella barra del browser.

1. **Il browser separa le parti dell’indirizzo.** `https` indica il protocollo sicuro da usare; `www.example.com` è il nome del sito, o **nome host**; `/negozio` indica la pagina richiesta. Per trovare il server, il browser deve prima risolvere il nome host.
2. **Cerca una risposta già in memoria.** Browser, sistema operativo o rete locale potrebbero avere ancora un risultato DNS valido in **cache**. Se lo trovano, spesso non serve chiedere altrove. Le risposte hanno in genere una durata, detta **TTL** (*Time To Live*), trascorsa la quale la cache va aggiornata.
3. **Se serve, chiede a un resolver DNS.** È il servizio che cerca la risposta per conto del dispositivo. Spesso è fornito dal provider Internet, dall’azienda o da un servizio DNS scelto nelle impostazioni. Il computer di solito interroga questo **resolver ricorsivo**: “Trova per me l’indirizzo di questo nome e restituiscimi il risultato”.
4. **Il resolver consulta la gerarchia DNS.** Se non ha già la risposta in cache, può chiedere indicazioni ai server DNS, procedendo dall’alto verso il basso:
   - un **server root** indica i server competenti per il suffisso finale;
   - un server del **TLD** (*Top-Level Domain*), per esempio `.com` o `.it`, indica chi gestisce quel dominio;
   - un **server DNS autorevole** per `example.com` fornisce la risposta ufficiale per quel dominio.
5. **La risposta torna al dispositivo.** Può contenere uno o più IP. Il resolver e il dispositivo possono conservarla in cache per il TTL indicato.
6. **Il browser contatta il server tramite Internet.** Si collega all’IP ottenuto, negozia la connessione HTTPS e invia la richiesta per `/negozio`. Il server (o un servizio che gli fa da tramite) restituisce la pagina, che il browser mostra.

Queste fasi sono una versione semplificata: alcune risposte sono già in cache, alcuni passaggi possono essere accorpati e grandi siti possono distribuire il traffico tra server diversi.

## I termini più comuni

- **Dominio:** un nome registrato, per esempio `example.com`. I nomi sono organizzati a livelli: in `www.example.com`, `.com` è il TLD, `example` è il dominio di secondo livello e `www` è un **sottodominio** (e anche il nome host richiesto).
- **Indirizzo IP:** l’indirizzo numerico usato per raggiungere un dispositivo o un servizio. IPv4 assomiglia a `192.0.2.10`; IPv6 è più lungo e usa anche lettere, per esempio `2001:db8::10`.
- **Resolver ricorsivo:** il servizio che riceve la domanda dal dispositivo e cerca la risposta completa, eventualmente interrogando altri server.
- **Server autorevole:** la fonte che pubblica le informazioni DNS ufficiali per uno o più domini.
- **Record DNS:** una voce della “rubrica” DNS. Alcuni tipi frequenti sono:
  - **A:** associa un nome a un indirizzo IPv4.
  - **AAAA:** associa un nome a un indirizzo IPv6.
  - **CNAME:** indica che un nome è un alias di un altro nome.
  - **MX:** indica quali server ricevono la posta elettronica del dominio.
  - **NS:** indica i server DNS autorevoli per il dominio.
- **Cache e TTL:** la cache conserva temporaneamente le risposte; il TTL indica per quanto tempo una risposta può essere riutilizzata prima di dover essere aggiornata.
- **Propagazione DNS:** espressione usata quando una modifica ai record diventa visibile in luoghi diversi. Non è un unico aggiornamento simultaneo: le cache possono continuare a usare la vecchia risposta finché il relativo TTL non scade.

## DNS e HTTPS non sono la stessa cosa

Il DNS aiuta a trovare un indirizzo; **non** scarica la pagina e, da solo, **non** cifra la connessione al sito. HTTPS protegge la comunicazione tra browser e sito dopo che il browser ha trovato dove collegarsi. Il DNS classico, inoltre, normalmente non cifra la richiesta DNS; esistono opzioni come **DNS over HTTPS (DoH)** e **DNS over TLS (DoT)** che cifrano quel tratto tra il dispositivo e il resolver. Questo non significa automaticamente che ogni parte della navigazione sia privata: dipende anche dagli altri servizi e soggetti coinvolti.

## In breve

**Nome del sito → ricerca DNS → indirizzo IP → connessione al server → pagina ricevuta.** Il DNS è quindi il sistema di ricerca che permette di usare nomi comprensibili alle persone al posto di ricordare gli indirizzi numerici dei server.