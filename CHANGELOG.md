# Math Wizard — Release Notes

### 🐛 Fix
- Generazione domande in Allenamento (v1.5.11): rimossa la vecchia limitazione `somma_massima` a 10 sull'Addizione; il rigeneratore anti-ripetizione ora rispetta Risultato Minimo/Massimo, Riporto e Prestito per tutte le operazioni.
- Ultime sessioni (v1.5.11): le righe lunghe non vengono più tagliate dopo 24 caratteri, ma ridotte di font per mostrarsi per intero.
- Log di avvio e crash (v1.5.12): il gioco registra ora avvio ed eccezioni non gestite (anche durante gli import iniziali) in `mathwizard.log`, su macOS in `~/Library/Application Support/MathWizard/`, per facilitare la diagnosi delle chiusure improvvise.
- Avvio su macOS (v1.5.13): corretto il crash al primo frame da incompatibilità del formato pixel del canvas 24bpp; log esteso anche a `~/Library/Logs/MathWizard/` e accanto alla `.app`.

### 🚀 Novità
- Log Sessioni (v1.5.14): dalle Opzioni il nuovo pulsante "Log Sessioni" (o tasto 7) mostra tutte le sessioni salvate del profilo attivo, dalla più recente alla più vecchia, con lo stesso formato delle "Ultime sessioni" di fine partita, riduzione automatica del font per non tagliare le righe e scorrimento con rotella, tasti Su/Giù o Invio per tornare indietro.
- Layout Log Sessioni (v1.5.15): le sessioni sono ora tabellate in colonne allineate con intestazione e righe alternate, come nella classifica online; la label inferiore è diventata "Giù / rotella: meno recenti" e quella superiore "Su / rotella: più recenti" è stata spostata verso l'alto.

### ✨ Miglioramenti
- Opzioni (v1.5.16): "Log Sessioni" è stato spostato sopra "Elimina profilo attuale", che resta l'ultima voce del menu.
- Riduzione timeout in Storia (v1.5.17): nuova opzione ON/OFF nelle Opzioni - Storia, attiva di default; con OFF il timeout non si riduce di un secondo dopo un livello risolto rapidamente.
- Menu principale (v1.5.18): al posto del pulsante "Profilo: nome profilo" c'è ora la miniatura del maghetto/streghetta del profilo attivo accanto all'ingranaggio delle opzioni, con tooltip col nome del profilo e click che apre l'elenco profili.
- Selezione profilo (v1.5.19): ogni profilo mostra alla sinistra del nome la miniatura del proprio personaggio (maghetto o streghetta), cliccabile anche per selezionare il profilo.
- Miniature profilo (v1.5.20): rimosso il quadrato dorato sull'hover nella selezione profilo; il tooltip del menu principale usa ora lo stesso sfondo arrotondato e la stessa trasparenza dei tooltip delle opzioni, senza angoli scuri fuori dal bordo.
- Menu principale (v1.5.21): sull'ingranaggio delle opzioni compare ora il tooltip "Impostazioni" al passaggio del mouse, con lo stesso stile degli altri tooltip.
- Menu principale (v1.5.22): allineati in altezza e sul margine destro il tooltip "Impostazioni" e quello del nome del profilo.
