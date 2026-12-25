# Saudi League · materiali recuperati il 24 dicembre 2026

La fonte operativa è [PannaData, release opta-latest](https://github.com/peteowen1/pannadata/releases/tag/opta-latest), indicata nel README del generatore Abha. Nessuna statistica di MATAnalysis è stata importata. Su GitHub vengono versionati i dati elaborati in un repository privato. La directory recupero è esclusa da Git per mantenere locali i dati grezzi, i pesi e gli allegati.

## Mappa della cartella

- [Parquet originali online](recupero/parquet) contiene eventi sauditi, calendario, formazioni e anagrafiche. Gli ultimi tre file includono anche altre competizioni. Gli hash SHA-256 dei quattro file coincidono con [l’indice GitHub salvato](recupero/release.json). Il [manifesto dei file](recupero/verifica/fonti.csv) riporta date e URL. Il tag online può cambiare.
- [Estratti e verifiche](recupero/verifica) contiene calendario, formazioni e anagrafiche limitati alla Saudi League. Per gli eventi usare direttamente events_Saudi_League.parquet. Collegare i dati con match_id, team_id e player_id. Il nome può variare tra le fonti. I convocati senza minuti restano nello storico.
- [Allegati originali](recupero/originali) conserva i Parquet precedenti, [Abha V8](recupero/originali/Abha_V8_IT.html), logo, builder, Saudi Football DNA e quattro archivi Zekri. Il vecchio builder è una versione preliminare. Evitare di confonderlo con il generatore del 20 dicembre.
- [Sorgenti estratti](recupero/sorgenti) contiene codice, documentazione e griglie xT. I file tabellari di ricerca sono conservati negli ZIP. I vecchi script possono richiedere percorsi specifici.
- [Modelli](recupero/modelli/modelli_esportati) contiene i 233 file joblib con relativi descrittori JSON dalla cartella offline saudita. Per V8 il modello xG è fixed_contextual_nonpenalty e la griglia xT è la colonna fixed di zekri_value/xt_grid.csv. PSxG e VAEP sono refit documentati per scikit-learn 1.8.0. Non sono stati riaddestrati.

## Controlli

Con Python 3.12, pandas, pyarrow e numpy, eseguire `python3 verifica.py` dalla cartella del progetto per ripetere i controlli locali. Lo script non scarica nuovi dati.

- [14 stagioni](recupero/verifica/stagioni.csv) dal 2013/14 al 2026/27. Sono presenti 5.092.356 eventi e 3.107 gare marcate Played. Il 2019/20 in questa fonte si ferma al 13 marzo con 176 gare. Lo storico non garantisce la copertura di ogni partita disputata.
- [Sette eccezioni storiche](recupero/verifica/eccezioni.csv) su 3.107 gare. Sei sotto i 1.000 eventi, di cui due con punteggio discordante, e una con 24 titolari. Il filtro di controllo considera almeno 1.000 eventi come nel builder, punteggio da eventi di tipo 16 con autogol Q28, 22 titolari e minuti valorizzati. Non elimina alcuna riga.
- [Stagione 2026/27](recupero/verifica/squadre.csv) fino al 21 dicembre. Tutte le 144 partite superano i controlli, con 232.237 eventi e 18 squadre. Rispetto agli allegati precedenti ci sono 9 gare e 14.780 eventi in più. Abha ha 16 gare con 26.291 eventi complessivi, inclusa Al Hilal–Abha 1–0 del 17 dicembre. Al Fateh ha 16 gare con 25.218 eventi. I totali per club comprendono entrambe le squadre.
- [Confronto Abha V8](recupero/verifica/confronto_v8.csv) su 15 gare. I 24.372 eventi inclusi nell’HTML hanno tutti una corrispondenza univoca. Verificati xG e xT dai dati online e somma delle componenti VAEP. Conservati i valori originali di 91 PSxG e 16.571 VAEP. La verifica della somma non equivale a una nuova inferenza VAEP. La V8 contiene il Build-up Disruption di squadra, da distinguere da un eventuale xG Buildup individuale.

## V9 recuperata e verificata

Il [pacchetto del 20 dicembre](recupero/originali/Saudi_Reports_Models_Refresh_2026-12-20.zip) comprende [Abha V9](recupero/v9/Abha_V9_IT.html), [Al Fateh V1](recupero/v9/Al_Fateh_V1_IT.html), il codice e i Parquet di confronto. L’archivio originale contiene 142 gare di campionato, comprese 16 dell’Abha. Il nuovo estratto ne aggiunge due del 21 dicembre.

Il confronto per match_id ed event_id copre 228.120 eventi su 228.120. Contesti e valori mancanti coincidono. Gli scarti massimi assoluti sono inferiori a 10⁻¹² su 3.720 xG, 1.212 PSxG e 158.650 VAEP. La serie xT V9 è identica sui 115.002 passaggi valutati. La griglia ricostruita nella V9 assegnava valori positivi a 4.250 passaggi non riusciti. L’app conserva quella serie come xT netto V9 e usa per le altre colonne xT la griglia fixed originale, in cui un errore perde il valore della cella di origine.

Per i criteri delle statistiche individuali e le istruzioni di aggiornamento vedi [README](README.md).
