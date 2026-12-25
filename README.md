# Saudi Pro League

Report di campionato, squadra, partita e giocatore a partire dai Parquet delle 14 stagioni dal 2013/14 al 2026/27.

## Streamlit

- Repository [mattiabozzetti/saudi-pro-league](https://github.com/mattiabozzetti/saudi-pro-league)
- Branch `main`
- File principale `app.py`
- Python `3.12` e dipendenze in `requirements.txt`

I dati elaborati sono in `data/`. L’app non richiede credenziali per leggere i Parquet. I dati grezzi e i pesi dei modelli restano esclusi dal repository.

Per avviare una copia locale dal repository esegui questi comandi dalla cartella del progetto.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
```

## Sul Mac dopo l’installazione

Apri **Avvia.command** con un doppio clic dalla cartella del progetto. L’app risponde su [127.0.0.1:8501](http://127.0.0.1:8501). Se avviata dal Terminale, tieni aperta la finestra. Per fermarla usa Ctrl+C.

- **Campionato** mostra classifica, andamento e confronto con la lega. Scegli la squadra in evidenza e una famiglia di metriche. La sintesi contiene 18 indicatori. *Tutte le metriche* riunisce i 200 indicatori disponibili. Ogni punto corrisponde alla media di un club nelle partite del periodo, dal minimo a sinistra al massimo a destra. Passa sul punto o usa Tab per leggere squadra e valore. I punti ravvicinati mostrano anche i club vicini. La media di lega pesa ogni squadra allo stesso modo. Le medie dei rapporti escludono le gare prive di denominatore valido. In fondo alla pagina puoi generare uno ZIP con un HTML per club, la classifica HTML e tre CSV. La classifica è calcolata sui risultati disponibili con differenza reti e gol fatti come criteri di spareggio.
- **Squadre** usa tutte le gare del periodo come impostazione iniziale. Il menu *Finestra nel periodo* seleziona l’ultima gara o le ultime 3, 5 o 10 gare comprese nell’intervallo. I confronti con la lega usano le date della finestra scelta. In *Rendimento* scegli *Totali* o *Medie per gara* per i sei indicatori in alto. Risultati, mappe e dati della rosa mantengono le unità indicate. Il report completo e la V9 interattiva di squadra usano le gare incluse nella finestra.
- **Partite** mostra le due squadre affiancate e le curve cumulative per minuto. Le due colonne condividono frazione e intervallo di minuti. In *Passaggi* tipo ed esito valgono per entrambe. Puoi scegliere passatore e destinatario per ciascun club. Il menu *Squadra* in alto filtra il calendario.
- **Giocatori** apre la panoramica con i valori e i percentili divisi per famiglia. La heatmap dei tocchi è accanto al profilo di giocatori e portieri. Con un secondo giocatore le due mappe usano la stessa scala. Per i giocatori di movimento sono disponibili 119 indicatori. *Mappe principali* riunisce shotmap, porta, xT, VAEP, Buildup e progressivi. Il menu *Analisi giocatore* offre ulteriori mappe e lo storico delle partite.
- **Portieri** apre la panoramica completa con le famiglie specifiche in alto. *Card portiere* mostra tiri, porta, uscite e distribuzione. Il confronto è tra portieri.
- **Ranking** si apre sui leader per gol, assist su azione stimati, xG, npxG, VAEP, xT positivo, xA e xT netto. Puoi cambiare le metriche, il numero di posizioni, il ruolo, la soglia e la modalità di calcolo. *Confronto giocatori* mostra le distribuzioni a punti. Scegli un giocatore da evidenziare e fino a cinque metriche o famiglie. Il club restringe la scelta del giocatore. I punti sono riferiti a tutti i club per il ruolo e il minutaggio selezionati. Le famiglie sono medie dei percentili disponibili. Le posizioni seguono l’ordine decrescente anche per grandezze come perdite o falli. Il CSV è disponibile sotto il grafico.
- **Metriche** permette di cercare e scaricare il catalogo di 139 indicatori individuali. L’elenco comprende rapporti e metriche riservate ai portieri. La stessa schermata elenca i 58 indicatori tattici della V9.
- **Archivio** elenca le gare escluse e, nella cartella completa, i report originali Abha e Al Fateh.

In **Giocatori** e **Portieri** scegli *Finestra nel periodo* per includere tutte le presenze, l’ultima o le ultime 3, 5 o 10. Prima viene applicato il filtro *Periodo* in alto. Ogni giocatore viene valutato sulle proprie presenze effettive, fino al limite scelto. Le date possono quindi variare tra i giocatori. Anche i percentili, i confronti, le mappe e i dati esportati seguono questa regola. Se nella finestra ci sono solo ingressi dalla panchina, il ruolo di confronto viene recuperato dalle presenze con ruolo noto nel periodo. Nella scheda giocatore lo storico confronta le stagioni disponibili per intero. I giocatori trasferiti sono aggregati per ID anche quando il filtro club restringe l’elenco. Nel report di squadra contano solo le prestazioni con quel club.

## Aggiornamento

Apri **Aggiorna.command** con una connessione attiva. A fine elaborazione ricarica l’app. Lo script usa la [release PannaData opta-latest](https://github.com/peteowen1/pannadata/releases/tag/opta-latest), confronta gli SHA-256 e scarica solo i Parquet cambiati. Controlla dimensioni, hash, risultati ricostruiti, numero di titolari, minuti e almeno 1.000 eventi per gara.

Quando cambiano i file rielabora l’ultima stagione e quelle con nuove gare valide o un diverso numero di eventi. Si ferma se perderebbe una gara già inclusa. Prima della sostituzione salva la versione precedente in `recupero/storico/` e verifica lo ZIP dei report. Per correzioni storiche a parità di conteggio usa `--tutte`. Non ci sono aggiornamenti pianificati o pubblicazioni automatiche.

Comandi dalla cartella locale con Python 3.12 e ambiente già predisposto

```sh
.venv/bin/python aggiorna.py --prova
.venv/bin/python aggiorna.py --tutte
.venv/bin/python esporta.py 2026-2027
.venv/bin/python -m unittest discover -v
.venv/bin/python -m tests.viste
.venv/bin/python -m tests.smoke
```

La prova è offline e lascia intatto lo storico. Il ricalcolo completo richiede i pesi e le sorgenti locali in `recupero/` e le dipendenze in `requirements-models.txt`. I report compatti sono in `report_generati/`. Per la provenienza dei file vedi [RECUPERO.md](RECUPERO.md).

## Metodo

La base iniziale copre 3.100 gare su 3.107 in 14 stagioni dal 2013/14. Il 2019/20 si ferma al 13 marzo. Le gare escluse restano nei dati originali. Nel 2026/27 sono incluse le prime 144 gare disponibili fino al 21 dicembre 2026. Per le stagioni con giocatori non identificati l’app indica la quota di azioni VAEP attribuibili.

- Gli npxG sommano gli xG dei tiri diversi dai rigori, indipendentemente dall’esito. Gli npxGA sono gli npxG concessi. Le due race sono affiancate e hanno gli stessi assi. Nei grafici temporali sovrapposti la linea npxG è tratteggiata. Per i portieri si usano i tiri attribuiti durante la loro presenza in porta. Nei Parquet storici si sottrae il valore fisso del modello per ogni rigore affrontato.
- xG, PSxG e VAEP usano i pesi recuperati dal progetto, senza nuovo addestramento. PSxG considera i tiri in porta con coordinate valide, esclusi rigori e autogol. I valori passati sono retrospettivi.
- xT usa la griglia originale fixed 12 × 8. La serie separata **xT netto V9** permette di replicare la griglia ricostruita nell’HTML di dicembre, che poteva premiare anche passaggi falliti.
- **xG Buildup** è un’estensione individuale. Per ogni tiro su azione o contropiede attribuisce l’xG una volta a ciascun partecipante precedente con passaggio, dribbling o riconquista riusciti, esclusi tiratore e autore dell’ultimo passaggio collegato. Il BDP della V9 misura invece la pressione della squadra sulla costruzione avversaria.
- Per 90 minuti si moltiplica il totale per 90 e si divide per i minuti. Il percentile è la quota percentuale dei giocatori con valore minore o uguale, a parità di stagione, periodo e gruppo. Con meno di tre valori o valori tutti uguali il percentile è assente. La soglia predefinita è 450 minuti, ridotta per periodi brevi. Nello ZIP standard è fissa a 450. Sotto soglia è visibile un confronto esterno al campione.
- Il ruolo viene dai minuti prevalenti da titolare. Chi ha solo presenze da subentrato può essere confrontato con tutta la lega.

## Lettura dei grafici

- *Giocatori in passmap* controlla le mappe dei passaggi, le reti e i relativi conteggi. *Con sostituzioni* considera tutti. *Solo titolari* esclude i passaggi di chi è subentrato e quelli con un subentrato come destinatario stimato. *Fino al primo cambio* si ferma prima della prima sostituzione di ciascuna squadra in ciascuna gara, anche se il filtro minuti inizia più tardi.
- Nella singola gara la rete mostra tutti i giocatori con collegamenti. Nelle reti aggregate vengono mostrati fino a 14 giocatori. La dimensione dei pallini aumenta con i passaggi effettuati e ricevuti di cui è stato possibile stimare il destinatario. In partita il massimo è comune a entrambe le squadre. Il numero tra parentesi accanto al nome indica i coinvolgimenti.
- Sulle shotmap e sulla porta, passa il mouse su un punto o raggiungilo con il tasto Tab per vedere tiratore, minuto, gara, data e stime disponibili.

- La heatmap dei tocchi conta le azioni sul pallone con coordinate valide nelle presenze selezionate. Il feed non rileva tutti i contatti fisici. Oltre a passaggi, dribbling e tiri, il conteggio comprende azioni difensive, recuperi, controlli, perdite, duelli aerei vinti e interventi dei portieri. Le ricezioni stimate non generano un secondo tocco. I numeri sul campo restano totali anche nella vista per 90 minuti.
- Le mappe del campo sono orientate da sinistra a destra per la squadra osservata. La shotmap è verticale. La porta usa le coordinate Opta Q102 e Q103 con la stessa scala della V9. Il colore indica l’esito e il raggio cresce con la probabilità.
- Le coppie di heatmap in Partite usano la stessa scala. Le altre heatmap hanno scala locale. Le etichette riportano i totali nelle nove zone. Per il VAEP e le altre mappe con segno il rosso indica un saldo negativo. Per evitare sovrapposizioni i grafici più densi mostrano un campione uniforme delle traiettorie e segnalano il limite. Le mappe di passaggio di una singola gara usano tutte le traiettorie disponibili.
- I progressivi a doppia soglia riducono del 25% o più la distanza euclidea dal centro della porta e del 10% o più la distanza dal fondo. Le colonne V9 usano la soglia longitudinale di 20 punti su 100. Il campo di riferimento è 105 × 68 m.
- I punti attesi derivano dalla distribuzione dei risultati possibili trattando le conclusioni come prove indipendenti con probabilità xG. Tre punti per la vittoria, uno per il pareggio. Gli assetti iniziali sono stimati dai ruoli della formazione. Una rete per modulo comprende le gare iniziate con quel modulo, con il filtro sostituzioni selezionato.
- I collegamenti di passaggio e le conduzioni sono inferiti dagli eventi. Le reazioni dopo perdita misurano il primo intervento difensivo osservato entro sei secondi. I piazzati mostrano le conclusioni entro trenta secondi nella sequenza. Queste regole sono riportate nell’app.
- I gol evitati usano esclusivamente tiri con PSxG valido. I tiri senza un portiere identificabile dopo cambi o espulsioni restano nei dati collettivi. La versione iniziale 2026/27 attribuisce tutti i 1.302 tiri nello specchio, di cui 1.241 con PSxG. Nelle altre stagioni restano 6 tiri in porta senza attribuzione. Sono stati ricondotti al difensore 865 su 933 tiri bloccati della stagione 2026/27 con abbinamento univoco entro un secondo.
- Il GPV v0.2 richiede la geometria simultanea di portiere, difensori e attaccanti e il gruppo di tiri comparabili del training di ciascun fold. I soli pesi e le coordinate della conclusione non bastano. Senza tracking restano fuori anche i movimenti senza palla, le linee effettivamente superate, le pressioni osservate e i dati di corsa.

## Aggiornamenti su GitHub

Il repository include `app.py`, `analytics.py`, `report.py`, `interattivo.py`, `esporta.py`, `campo.py`, `ranking.py`, `viste.py`, `indicatori.py`, `requirements.txt`, `styles/`, `.streamlit/config.toml`, `data/` e i test. La cartella `data/` contiene i Parquet per stagione e le definizioni delle metriche. Dopo ogni aggiornamento si può registrare una nuova revisione di questa cartella. I file grezzi, i pesi, gli originali e i report esportati sono esclusi da Git. Verificare le condizioni di distribuzione dei dati prima di condividerli.

Per eseguire la versione compatta in un ambiente Python 3.12 con le dipendenze di `requirements.txt` usa `python -m streamlit run app.py`. Include la generazione interattiva V9 con il modello HTML senza dati incorporati e i Parquet di campo. Il download degli originali e l’aggiornamento dai dati grezzi restano nella cartella completa del Mac. Il singolo file più grande è inferiore a 15 MB. Lo ZIP è destinato al trasferimento e va estratto prima di versionare il progetto.

## Report PDF

In Squadre, Partite, Giocatori, Portieri e Ranking scegli i filtri, premi **Prepara PDF** e poi **Scarica PDF**. Il file A4 conserva il periodo, le unità e i confronti. Quando cambi la selezione rigenera il PDF.

La scheda individuale raccoglie panoramica, mappe principali, vista corrente ed eventuale card portiere. Per includere lo storico seleziona *Storico e partite*. I dettagli dei punti e le definizioni delle metriche sono in appendice. Nel Ranking i leader includono i pari merito. Il confronto aggiunge una tabella con valore, scala e posizione per ogni giocatore.

La stampa usa Playwright e Chrome o Chromium sullo stesso computer dell’app. Sul Mac viene rilevato Google Chrome nella cartella Applicazioni. Su Community Cloud le dipendenze di sistema sono in packages.txt. In alternativa installa il browser con `.venv/bin/python -m playwright install chromium`. Per provare gli export esegui `.venv/bin/python -m tests.pdf_export`.

Il PDF Partite confronta le due squadre per l’intera gara, con andamento, formazioni, indicatori tattici e mappe affiancate. Le viste filtrate che cambiano i grafici sono incluse come approfondimento. Il PDF Squadre comprende il report completo per la finestra scelta e la vista selezionata. Per entrambi è possibile togliere l’appendice dei dettagli mantenendo i grafici.
