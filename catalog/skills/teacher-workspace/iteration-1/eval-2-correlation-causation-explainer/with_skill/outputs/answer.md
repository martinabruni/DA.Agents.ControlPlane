# Correlazione e causalità: qual è la differenza?

Per capire la differenza, partiamo da due domande diverse:

- **Correlazione:** due fenomeni tendono a variare insieme?
- **Causalità:** un cambiamento in un fenomeno produce, almeno in parte, un cambiamento nell’altro?

Sono domande collegate, ma non equivalenti. Osservare che due cose compaiono insieme può suggerire un’ipotesi causale; da solo, però, non dimostra che una provochi l’altra.

## Che cosa significa correlazione

Due variabili sono correlate quando i loro valori mostrano un’associazione: sapere qualcosa dell’una aiuta, almeno in una certa misura, a prevedere l’altra.

- **Correlazione positiva:** al crescere di una variabile, tende a crescere anche l’altra. Per esempio, in genere, più ore si dedica allo studio, più alto tende a essere il punteggio a un esame.
- **Correlazione negativa:** al crescere di una variabile, l’altra tende a diminuire. Per esempio, più ci si allontana da una sorgente sonora, più basso tende a essere il volume percepito.
- **Correlazione nulla o debole:** non emerge un’associazione lineare chiara. Questo non esclude necessariamente ogni tipo di relazione: potrebbe esserci, per esempio, una relazione curva o più complessa.

Per due variabili numeriche si usa spesso il **coefficiente di correlazione di Pearson**, indicato con *r*: varia da −1 a +1. Un valore vicino a +1 indica una forte associazione lineare positiva; vicino a −1 una forte associazione lineare negativa; vicino a 0 poca o nessuna associazione **lineare**. Il coefficiente descrive un’associazione nei dati: non indica, da solo, che cosa causi che cosa.

## Che cosa significa causalità

Dire che **X causa Y** significa che cambiare X, mantenendo appropriato il confronto, cambierebbe Y. In statistica causale, l’idea si esprime spesso confrontando due scenari ipotetici per la stessa unità: il risultato con l’intervento e il risultato senza. Poiché non possiamo osservare contemporaneamente entrambi gli scenari per la stessa persona, servono metodi e assunzioni per stimare la differenza.

Per esempio, chiedersi se un corso di recupero migliori i voti non equivale a chiedersi se chi frequenta il corso abbia voti diversi da chi non lo frequenta. Gli studenti che scelgono di seguirlo potrebbero già avere voti più bassi, più motivazione o maggiore supporto: occorre distinguere l’effetto del corso da queste differenze.

## Esempio: gelati e annegamenti

Nei mesi caldi si osservano spesso più vendite di gelato e più annegamenti. Le due quantità sono quindi correlate, ma sarebbe sbagliato concludere che mangiare gelato provochi annegamenti.

Una spiegazione plausibile è una **terza variabile**, la temperatura o la stagione: quando fa caldo, più persone comprano gelati e più persone nuotano. La maggiore esposizione all’acqua può aumentare il rischio di annegamento. In forma semplificata:

**caldo/estate → più vendite di gelato**  
**caldo/estate → più persone in acqua → più annegamenti**

Il legame osservato tra gelati e annegamenti non dimostra un nesso causale tra i due.

## Quando la correlazione è utile, e che cosa non basta a dimostrare

La correlazione può essere utile per individuare schemi, fare previsioni e generare ipotesi. Se un indicatore è associato a un esito, può aiutare a prevederlo anche senza esserne la causa. Ma una previsione accurata non risponde automaticamente alla domanda «che cosa succederebbe se intervenissimo?». Per esempio, un barometro può aiutare a prevedere un cambiamento del tempo; non è il barometro a causarlo.

Per sostenere una conclusione causale, in genere bisogna valutare almeno:

1. **Ordine temporale:** la presunta causa deve precedere l’effetto. Se l’ordine non è chiaro, la causalità inversa è possibile.
2. **Cause comuni e confondenti:** una variabile che influenza sia X sia Y può creare o alterare l’associazione osservata.
3. **Selezione e misurazione:** chi entra nei dati e come si misurano le variabili possono distorcere il risultato.
4. **Spiegazioni alternative e meccanismi:** occorre chiedersi se altre ipotesi plausibili spiegano i dati e se la relazione proposta ha senso nel contesto.
5. **Disegno dello studio e assunzioni:** non basta applicare una formula; conta come sono stati raccolti i dati e quali ipotesi si fanno.

Un **esperimento randomizzato**, quando è etico e praticabile, assegna casualmente i partecipanti a un intervento o a un confronto. La randomizzazione tende a rendere i gruppi comparabili anche rispetto a fattori non osservati, aiutando a stimare l’effetto dell’intervento. Non è sempre possibile o etico sperimentare: in quel caso si possono usare studi osservazionali e metodi causali, ma occorre dichiararne le assunzioni e considerare i possibili confondenti. Nessun metodo elimina automaticamente ogni incertezza.

## Errori comuni

- **«Correlazione significa causalità».** Due variabili che si muovono insieme non provano che una produca l’altra.
- **Ignorare una causa comune.** Il caldo può aumentare sia le vendite di gelato sia le nuotate: senza considerarlo, si attribuisce al gelato un’associazione che ha un’altra spiegazione.
- **Scambiare causa ed effetto.** Se l’uso di un servizio è associato a un problema, il problema potrebbe spingere le persone a usare il servizio, anziché il contrario. L’associazione, da sola, non stabilisce la direzione.
- **Confondere “prima” con “a causa di”.** Che Y venga dopo X è necessario per una causa diretta, ma non è sufficiente: potrebbe esserci una terza variabile o una coincidenza.
- **Pensare che “correlazione non implica causalità” significhi “la correlazione non conta”.** La correlazione può essere un indizio importante e motivare ulteriori indagini; semplicemente, non è una prova conclusiva di causalità.
- **Interpretare una correlazione vicina a zero come assenza di qualsiasi relazione.** Pearson misura soprattutto associazioni lineari: una relazione a U, per esempio, può avere correlazione lineare bassa pur essendo molto regolare.
- **Generalizzare troppo dai risultati.** Un’associazione osservata in un gruppo, in un luogo o in un periodo potrebbe non valere altrove. Inoltre, un’associazione tra gruppi non descrive necessariamente le relazioni tra individui: passare dal livello del gruppo a quello individuale può portare alla **fallacia ecologica**.
- **Cercare molte associazioni e riportare solo quelle sorprendenti.** Se si testano moltissime coppie di variabili, alcune sembreranno associate per caso; è importante considerare quante analisi sono state tentate e cercare conferme indipendenti.

## Un metodo rapido per ragionare

Quando leggi «X è associato a Y», chiediti:

1. Si parla di una correlazione osservata o di un effetto causale stimato?
2. X accade prima di Y? Potrebbe essere vero anche il contrario?
3. Una terza variabile potrebbe influenzare entrambi?
4. Chi è stato incluso nello studio e come sono state misurate le variabili?
5. Quale disegno o metodo sostiene l’interpretazione causale, e quali assunzioni richiede?

**In breve:** la correlazione descrive come due variabili si associano nei dati; la causalità riguarda che cosa cambierebbe in un esito se intervenissimo sulla presunta causa. La prima può suggerire la seconda, ma per concludere che c’è un effetto causale servono un ragionamento e prove più forti.