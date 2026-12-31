"""Catalogo comune per le viste, le esportazioni e la documentazione."""
import pandas as pd

# id | nome | calcolo o perimetro | eventuale rapporto di totali
SPEC = """
#Finalizzazione
goals|Gol|Gol esclusi gli autogol
shots|Tiri|Conclusioni inclusi pali e tiri respinti
sot|Tiri in porta|Gol e conclusioni parate, esclusi i blocchi Q82
on_pct|Nello specchio %|Tiri in porta su tiri|sot shots 100
conversion|Conversione %|Gol su tiri|goals shots 100
np_goals|Gol senza rigori|Gol esclusi rigori e autogol
np_shots|Tiri senza rigori|Conclusioni esclusi i rigori
pen_shots|Rigori calciati|Tiri con qualificatore di rigore
pen_goals|Rigori segnati|Gol su rigore
header|Colpi di testa|Conclusioni di testa
headed_goals|Gol di testa|Gol su colpo di testa
blocked|Tiri murati|Conclusioni fermate da un blocco
big_shots|Grandi occasioni|Tiri con qualificatore Opta 214
box_shots|Tiri in area|Origine dentro i 16,5 m e i 40,32 m di larghezza
post|Legni|Eventi di tipo 14
#Qualità del tiro
xg|xG|Somma delle probabilità del modello contestuale del progetto
xg_npxg|npxG|Somma xG senza rigori
psxg|PSxG|Modello post tiro sui tiri in porta con coordinate valide, senza rigori
xg_shot|xG per tiro|Qualità media delle conclusioni|xg shots 1
np_quality|npxG per tiro|Qualità media esclusi i rigori|xg_npxg np_shots 1
xg_op|xG su azione|Gioco aperto e contropiede
finishing|Gol meno xG|Gol segnati meno xG
sga|PSxG meno npxG|PSxG totale meno xG senza rigori
sga_rate|SGA per npxG %|Differenza post tiro rapportata ai npxG|sga xg_npxg 100
#Finalizzazione su piazzato
xg_set|xG da piazzato|Corner, punizioni e rimesse, senza rigori
xg_corner|xG da corner|Tiri in contesto corner
xg_fk|xG da punizione|Somma delle punizioni dirette e indirette
xg_direct_fk|xG da punizione diretta|Tiro diretto in porta da calcio di punizione
xg_indirect_fk|xG da punizione indiretta|Tiri in contesto indirect_fk
xg_fk_second|xG punizione · 2° tocco|Primo tiro dopo un solo evento intermedio nella stessa sequenza entro 30 s. Stima da eventi
xg_throw_in|xG da rimessa laterale|Tiri in contesto throw_in
#Catene e contropiede
xg_chain|xG Chain|xG senza rigori dei possessi partecipati, una volta per giocatore. Stop al cambio squadra, interruzione, ripresa o pausa oltre 20 s
xt_chain|xT Chain positivo|Somma xT positivo dei possessi partecipati, una volta per giocatore
xg_fast|xG in contropiede|Contesto fastbreak del modello
xg_chain_fast|xG Chain in contropiede|xG senza rigori nelle sequenze partecipate entro 12 s da recupero, intercetto o contrasto riuscito, fino al prossimo recupero o fine possesso
xt_chain_fast|xT Chain in contropiede|xT positivo nella stessa finestra di 12 s da riconquista, anche senza tiro
#Costruzione, piazzati e transizioni
buildup|xG Buildup|xG su azione ai partecipanti precedenti, una volta per tiro, esclusi assistente e tiratore
recv_xt|xT Received|xT positivo dei passaggi su azione con ricezione stimata entro 8 s e 12 m
corner100|xG per 100 corner|xG prodotti entro 30 s nello stesso possesso per 100 corner battuti dal giocatore|corner_created corners 100
first_pct|First Contact %|Corner battuti in area con primo contatto della propria squadra tra quelli con contatto identificato entro 8 s|contact_won contact_known 100
break_pct|Partecipazione ai contropiedi %|Quota delle transizioni della squadra nelle gare disputate a cui partecipa il giocatore. Tiro o xT positivo entro 12 s dalla riconquista|breaks_in breaks_team 100
second_xg|Second Ball xG|xG dei propri tiri nello stesso possesso entro 10 s da un recupero entro 5 s da una respinta o duello aereo vinto
#Creazione
xa|xA su tiro|xG del tiro su azione collegato all’ultimo passaggio entro 10 s e 12 m
keypasses|Passaggi chiave|Passaggi che producono xA su tiro
assists|Assist su azione stimati|Passaggi chiave seguiti da gol secondo la regola xA
xa_cross|xA da cross|Quota di xA da cross
contributions|Azioni di Buildup|Eventi accreditati di xG Buildup
received|Ricezioni stimate|Primo contatto di un compagno entro 8 s e 12 m dall’arrivo, su azione
recv_final|Ricezioni ultimo terzo|Arrivo del passaggio ricevuto nel terzo offensivo
recv_box|Ricezioni in area|Arrivo del passaggio ricevuto in area
#Passaggi
passes|Passaggi su azione|Passaggi escluse riprese di gioco
completed|Passaggi riusciti|Passaggi completati su azione
accuracy|Precisione %|Completati su tentati in gioco aperto|completed passes 100
all_pass|Passaggi incluse riprese|Tutti gli eventi di passaggio, tipo 1
all_ok|Riusciti incluse riprese|Passaggi riusciti anche da fermo
all_pct|Precisione totale %|Precisione incluse riprese|all_ok all_pass 100
forwards|Passaggi in avanti|Arrivo più vicino alla linea di fondo avversaria
forward_ok|In avanti riusciti|Passaggi in avanti completati
forward_pct|Precisione in avanti %|In avanti riusciti su tentati|forward_ok forwards 100
longs|Lanci|Distanza almeno 30 m in gioco aperto
long_ok|Lanci riusciti|Lanci completati
long_pct|Precisione lanci %|Lanci riusciti su tentati|long_ok longs 100
long_share|Quota lanci %|Lanci su passaggi su azione|longs passes 100
pass_metres|Metri passati|Somma distanze dei passaggi su azione con arrivo noto
pass_length|Lunghezza media (m)|Metri totali per passaggio su azione|pass_metres passes 1
#Progressione
prog_try|Passaggi progressivi tentati|Riduzione di almeno il 25% della distanza dalla porta e del 10% di quella dal fondo
prog_ok|Passaggi progressivi riusciti|Progressivi completati secondo la doppia soglia del report
prog_pct|Precisione progressivi %|Progressivi riusciti su tentati|prog_ok prog_try 100
prog20|Progressivi V9 tentati|Avanzamento longitudinale di almeno 20 punti su 100
progressive|Progressivi V9 riusciti|Progressivi a soglia fissa V9 completati
advanced_m|Metri guadagnati|Solo avanzamento positivo dei passaggi riusciti su azione
switches|Cambi di gioco riusciti|Spostamento laterale di almeno metà larghezza
final_pass|Ingressi ultimo terzo|Passaggi completati da fuori a dentro il terzo offensivo
box_pass|Passaggi in area|Passaggi riusciti con destinazione in area
entries|Ingressi in area su passaggio|Passaggi riusciti da fuori a dentro l’area
zone14|Passaggi in zona 14|Arrivo riuscito nella fascia centrale davanti all’area
throughs|Filtranti|Passaggi con qualificatore 4
through_ok|Filtranti riusciti|Filtranti completati
crosses|Cross|Cross su azione con qualificatore 2
cross_ok|Cross riusciti|Cross completati su azione
cross_pct|Precisione cross %|Cross riusciti su tentati|cross_ok crosses 100
cutbacks|Scarichi riusciti|Da zona laterale avanzata verso il centro, almeno 3 punti indietro
#Dribbling e conduzioni
dribbles|Dribbling tentati|Uno contro uno tipo 3 esclusi gli allunghi Q211
takeons|Dribbling riusciti|Uno contro uno con esito positivo
dribble_rate|Dribbling riusciti %|Superamenti su tentativi|takeons dribbles 100
carries|Conduzioni stimate|Da ricezione o controllo al tocco successivo, 3–40 m in 1–8 s, massimo 10 m/s
carry_metres|Metri condotti stimati|Distanza delle conduzioni inferite
carry_progress|Conduzioni progressive stimate|Conduzioni stimate con la doppia soglia dei progressivi
carry_box|Ingressi in conduzione stimati|Conduzioni da fuori a dentro l’area
carry_xt|xT netto conduzioni stimate|Differenza di griglia tra fine e inizio della conduzione
carry_plus|xT+ conduzioni stimate|Soli incrementi da conduzione
dispossessed|Palloni sottratti|Perdite per intervento avversario, tipo 50
bad_touch|Controlli errati|Errori di controllo, tipo 61
#Valore delle azioni
xt_positive|xT positivo|Incrementi positivi dei passaggi su azione, griglia fixed 12 × 8
xt_net|xT netto|Differenza di griglia sui riusciti, meno origine sui falliti
xt_loss|xT perso|Valore assoluto delle variazioni negative
xt9|xT netto V9|Replica della griglia ricostruita del report originale
xt100|xT+ per 100 passaggi|Minaccia positiva per 100 passaggi su azione|xt_positive passes 100
vaep|VAEP|Somma delle componenti offensiva e difensiva
off|VAEP offensivo|Variazione della probabilità di segnare
def|VAEP difensivo|Riduzione della probabilità di subire gol
vaep_pos|VAEP positivo|Soli contributi VAEP positivi
vaep_neg|VAEP negativo|Soli contributi VAEP negativi
#Difesa e duelli
recoveries|Recuperi|Palloni recuperati, tipo 49
high_recoveries|Recuperi alti|Recuperi nell’ultimo 40% del campo
tackles|Contrasti|Interventi tipo 7
tackle_won|Contrasti vinti|Interventi tipo 7 con esito positivo
tackle_rate|Contrasti vinti %|Contrasti vinti su contrasti|tackle_won tackles 100
duels|Duelli difensivi a terra|Contrasti e tentativi falliti, tipi 7 e 45
interceptions|Intercetti|Passaggi intercettati, tipo 8
aerial|Duelli aerei|Contese aeree, tipo 44
aerial_wins|Duelli aerei vinti|Contese aeree con esito positivo
aerial_rate|Aerei vinti %|Duelli aerei vinti su disputati|aerial_wins aerial 100
clearance|Respinte|Rinvii difensivi, tipo 12
def_blocks|Tiri bloccati attribuiti|Tiro Q82 e intervento avversario tipo 10 univoci entro un secondo
block_xg|xG ribattuti|Somma degli xG dei tiri bloccati attribuiti
high_xg|xG dopo recupero alto|xG in 15 s nelle sequenze iniziate dal giocatore con recupero alto
recovery_xg|xG dopo recupero|xG in 15 s nelle sequenze iniziate dal giocatore con recupero
def_events|Azioni difensive|Contrasti, tentativi falliti, intercetti, respinte, recuperi e falli commessi
high_loss|Perdite alte|Passaggi falliti su azione o palloni sottratti nell’ultimo 40%
react6|Reazioni entro 6 s|Perdite alte seguite da intervento difensivo della squadra entro 6 s
reaction_rate|Reazione dopo perdita %|Reazioni di squadra dopo le perdite alte del giocatore, indicatore indiretto|react6 high_loss 100
fouls|Falli commessi|Falli con esito negativo
fouled|Falli subiti|Falli con esito positivo
yellow|Ammonizioni|Cartellino giallo Q31
red|Espulsioni|Rosso diretto o doppio giallo
#Riprese di gioco
corners|Corner battuti|Passaggi con qualificatore 6
free_kicks|Punizioni battute|Passaggi da punizione, esclusi i tiri diretti
throws|Rimesse laterali|Passaggi con qualificatore 107
goal_kick|Rinvii dal fondo|Passaggi con qualificatore 124
gk_short|Rinvii corti|Arrivo nei primi 40 punti di campo
gk_ok|Rinvii riusciti|Rinvii completati
kick_rate|Precisione rinvii %|Rinvii riusciti su effettuati|gk_ok goal_kick 100
#Portieri
faced|Tiri in porta subiti|Tiri nello specchio avversari durante la presenza in porta
saves|Parate|Tiri nello specchio subiti e non segnati, esclusi blocchi e autogol
save_pct|Parate %|Parate sui tiri in porta subiti|saves faced 100
box_faced|In porta da dentro area|Tiri nello specchio subiti dall’interno dell’area
conceded|Gol subiti|Reti durante la presenza in porta, inclusi autogol e rigori
faced_xg|xG affrontati|Tutti gli xG avversari durante la presenza in porta
faced_npxg|npxG affrontati|xG avversari senza rigori durante la presenza in porta
eligible|Tiri con PSxG|Tiri subiti con PSxG valido, senza rigori e autogol
faced_ps|PSxG affrontati|Somma PSxG validi subiti
ps_goals|Gol su tiri con PSxG|Gol subiti sul solo campione valutabile
prevented|Gol evitati|PSxG affrontati meno gol sul medesimo campione
prevent_rate|Gol evitati per PSxG %|Gol evitati su PSxG affrontati|prevented faced_ps 100
ps_quality|PSxG medio affrontato|PSxG per tiro valutato|faced_ps eligible 1
clean_sheet|Porte inviolate|Gare da almeno 90 minuti senza reti subite
penalties_faced|Rigori affrontati|Rigori avversari durante la presenza in porta
penalties_saved|Rigori parati|Rigori nello specchio senza gol
claims|Prese alte|Prese su palla alta, tipo 11
punches|Uscite di pugno|Respinte di pugno, tipo 41
sweeps|Interventi in uscita|Interventi da libero, tipo 59
pickups|Raccolte del portiere|Palloni raccolti, tipo 52
"""
LABELS, FAMILIES, DESCRIPTION, RATES = {},{},{},{}
for line in SPEC.strip().splitlines():
    if line.startswith('#'):
        group=line[1:]
        FAMILIES[group]=[]
        continue
    key,name,desc,*ratio=line.split('|')
    LABELS[key]=name
    DESCRIPTION[key]=desc
    FAMILIES[group].append(key)
    if ratio:
        a,b,n=ratio[0].split()
        RATES[key]=a,b,int(n)
GK=FAMILIES['Portieri']
SUMS=[k for k in LABELS if k not in RATES]


INPUTS=sorted({v for a,b,_ in RATES.values() for v in (a,b)}-set(SUMS))
SIX=FAMILIES['Costruzione, piazzati e transizioni']


def catalog():
    return pd.DataFrame([{'Area':group,'Metrica':LABELS[k],'Codice':k,'Calcolo':DESCRIPTION[k],
                          'Unità':'Rapporto' if k in RATES else 'Totale o per 90'}
                         for group,keys in FAMILIES.items() for k in keys])
