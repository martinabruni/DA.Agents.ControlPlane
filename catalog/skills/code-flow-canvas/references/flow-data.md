# Modello del canvas

Tutti i campi dell'esempio sono obbligatori, tranne `line` e `symbol` nei riferimenti (fornisci almeno uno dei due). Per elementi plurali usa array ordinati. Gli ID sono chiavi tecniche globalmente univoche per i blocchi e, separatamente, per contesti e aree.

```json
{
  "lang": "it",
  "title": "Importazione contatti",
  "intro": "Dalla lettura del file alle righe salvate.",
  "scope": "Solo il comando di importazione.",
  "areas": [
    { "id": "cli", "label": "Comando", "description": "Interazione con il terminale" },
    { "id": "parser", "label": "Parser", "description": "Legge e valida le righe" }
  ],
  "entries": ["check-file"],
  "contexts": [
    {
      "id": "import",
      "label": "Importazione",
      "title": "Leggi il file richiesto",
      "description": "Il parser si avvia solo se il file è leggibile.",
      "blocks": [
        {
          "id": "check-file",
          "area": "cli",
          "kind": "decision",
          "title": "Il file è leggibile?",
          "detail": "Se non riesce ad aprirlo, il comando termina con codice 2.",
          "sources": [{ "file": "src/import.py", "line": 12, "symbol": "run" }],
          "exits": [
            { "to": "read-rows", "label": "File aperto" },
            { "to": "exit-2", "label": "Apertura fallita" }
          ]
        },
        {
          "id": "read-rows",
          "area": "parser",
          "kind": "result",
          "title": "Restituisci le righe",
          "detail": "Legge il CSV e restituisce le righe decodificate al chiamante.",
          "sources": [{ "file": "src/parser.py", "symbol": "read_rows" }],
          "exits": []
        },
        {
          "id": "exit-2",
          "area": "cli",
          "kind": "error",
          "title": "Termina con codice 2",
          "detail": "Non legge né scrive contatti.",
          "sources": [{ "file": "src/import.py", "line": 14 }],
          "exits": []
        }
      ]
    }
  ]
}
```

- `entries`: gli ingressi reali, anche se sono più di uno. La prima scheda aperta è quella del primo ingresso. Non usare un ingresso fittizio per rendere raggiungibile un blocco isolato.
- `scope`: perimetro, esclusioni o limite di verifica utile a chi legge. Usa percorsi file relativi, non nomi personali o percorsi assoluti.
- `kind`: `action`, `decision`, `loop`, `parallel`, `error`, `result`, `boundary`. Un blocco può avere uscite indipendentemente dal tipo; `exits: []` conclude il ramo. Ogni `to` è l'ID del blocco di destinazione, anche tra contesti. Per un ciclo usa un'uscita che punta al blocco ripetuto e un'uscita di fine ciclo dal punto di decisione del codice.
- L'ordine di `blocks` è didattico, non l'ordine di esecuzione. Le uscite sono l'unica fonte dei collegamenti.
