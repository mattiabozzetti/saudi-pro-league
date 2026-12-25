import pdf_report
from datetime import datetime
import json
import re
import pandas as pd
import streamlit as st
from analytics import DATA, ROOT, ALL, ROLE, LABELS, club_metrics, keeper_values, with_npxga, coverage, percentiles, players, seasons, standings
import report as ui
from esporta import club_zip
import interattivo
import campo
import viste
from ranking import ranking
from indicatori import GK,RATES

st.set_page_config(page_title='Saudi Pro League',page_icon='⚽',layout='wide')
st.html('<style>'+ui.CSS+'</style>')


def show(html):
    # Markdown interpreta i rientri degli SVG multilinea come blocchi di codice.
    # st.html nella versione in uso rimuove i grafici SVG durante la sanitizzazione.
    inline = re.sub(r'[\r\n]+[ \t]*', ' ', ui.wrap(html))
    st.markdown(inline,unsafe_allow_html=True)


@st.cache_data(show_spinner=False,max_entries=20)
def load(season,signature):
    base = DATA/season
    t,l,s=(pd.read_parquet(base/(f+'.parquet')) for f in ('squadre','giocatori','azioni'))
    return with_npxga(t),keeper_values(l),s


def read(s):
    return load(s,tuple((DATA/s/(k+'.parquet')).stat().st_mtime_ns for k in ('squadre','giocatori','azioni')))


def csv(df):
    return df.to_csv(index=False,sep=';',decimal=',',float_format='%.6f').encode('utf-8-sig')


def exports(name,body,df,context='',extra=None):
    slug = re.sub(r'[^\w-]+','_',name).strip('_')
    file = f'{slug}_{season}_{end}'
    caption = f'{season} · {ui.date(start,True)} – {ui.date(end,True)}'
    if context: caption+=' · '+context
    a,b,pdf = st.columns([1.65,1.45,2])
    a.download_button('Scarica report HTML',ui.doc(name,caption,body),file+'.html','text/html',width='stretch',on_click='ignore')
    b.download_button('Esporta dati CSV',csv(df),file+'.csv','text/csv',width='stretch',on_click='ignore')


    if extra:
        appendix=True
        if page in ('Partite','Squadre'):
            appendix=st.checkbox('Includi appendice con i dettagli dei grafici',True,key='appendix_'+page,
                                 help='I grafici restano nel PDF. L’appendice elenca i dati visibili al passaggio del mouse e può aggiungere molte pagine.')
        with pdf:
            pdf_report.button(name,caption,body,file,extra=extra,appendix=appendix)


def history(pid,minimum,scope,per90,goal_role):
    rows = []
    cols=['faced','saves','save_pct','faced_xg','faced_npxg','faced_ps','prevented'] if goal_role else ['xg','xg_npxg','psxg','buildup','xt_positive','vaep']
    for year in years:
        _,l,_ = read(year)
        if not l.player_id.eq(pid).any(): continue
        p = players(l,per90)
        pc,_ = percentiles(p,minimum,scope,cols)
        r = p.loc[pid]
        vals = [year,e(r.team),e(r.role),int(r.minutes)]
        for k in cols:
            vals.append(ui.fmt(r[k])+' <small>· '+('P'+ui.fmt(pc.loc[pid,k],0) if pd.notna(pc.loc[pid,k]) else '—')+'</small>')
        rows.append(vals)
    return ui.panel('Storico del giocatore','Intere stagioni disponibili · stesso ID Opta · '+unit,
            ui.table(['Stagione','Squadra','Ruolo','Min',*[LABELS[k] for k in cols]],rows,(0,1,2)))


e = ui.e
years = seasons()
c1,c2,c3 = st.columns([3.15,1.38,1.47],vertical_alignment='center')
with c1: show(ui.MARK)
season = c2.selectbox('Stagione',years,label_visibility='collapsed',format_func=lambda x:x[:4]+'/'+x[-2:])
all_t,all_l,all_shots = read(season)
info = json.loads((DATA/season/'info.json').read_text())
dates = sorted(all_t.date.unique())
with c3.popover('Periodo',icon=':material/calendar_month:',width='stretch'):
    window = st.date_input('Intervallo di partite',value=(datetime.fromisoformat(dates[0]),datetime.fromisoformat(dates[-1])),
                        min_value=datetime.fromisoformat(dates[0]),max_value=datetime.fromisoformat(dates[-1]),format='DD/MM/YYYY',key='period'+season)
    st.caption('Cambia la data iniziale o finale per ricalcolare tutti i report.')
if len(window)!=2:
    st.info('Seleziona la data finale per completare il periodo.')
    st.stop()
start,end = [d.isoformat() for d in window]
t = all_t[all_t.date.between(start,end)]
if t.empty:
    st.info('Nessuna gara nel periodo. Modifica le date in alto.')
    st.stop()
l = all_l[all_l.match_id.isin(t.match_id)]
shots = all_shots[all_shots.match_id.isin(t.match_id)]
teams = sorted(t.team.unique())
page = st.radio('Sezione',['Campionato','Squadre','Partite','Giocatori','Portieri','Ranking','Metriche','Archivio'],horizontal=True,label_visibility='collapsed')
if start==dates[0] and end==dates[-1] and page=='Campionato':
    st.caption('Ultima gara inclusa · '+ui.date(end,True))
elif start!=dates[0] or end!=dates[-1]:
    st.caption(f'Periodo selezionato · {ui.date(start,True)} – {ui.date(end,True)} · {len(t)//2} gare')
if info['eccezioni'] or season=='2019-2020':
    st.caption(f'Stagione parziale · {info["partite"]} partite utilizzabili · {len(info["eccezioni"])} escluse dai controlli. Dettaglio in Archivio.')
cov = coverage(t,l)
if cov<.99999:
    st.caption(f'Le formazioni permettono di attribuire il {cov:.2%} delle azioni VAEP. Quelle senza giocatore identificato rimangono nel report di squadra.')
if page=='Campionato':
    overview = ui.league(t,players(l,False))
    show(overview)
    means,groups = club_metrics(t,l)
    a,b=st.columns(2)
    selected=a.selectbox('Squadra in evidenza',teams,key='league_highlight')
    family=b.selectbox('Famiglia di metriche',[*groups,'Tutte le metriche'],key='league_family')
    st.caption('Ogni pallino rappresenta una squadra. Passaci sopra per leggere nome e valore. '
               'La colonna Lega mostra la media delle squadre con dati disponibili.')
    comparison=ui.league_comparison(means,groups,selected,family)
    show(comparison)
    exports('Saudi Pro League',overview+comparison,standings(t),selected+' · '+family)
    with st.expander('Report di tutti i club · ZIP'):
        st.caption('Include classifica, report HTML, dati delle gare e percentili per ruolo su 90 minuti. Soglia di riferimento 450 minuti.')
        if st.button('Prepara tutti i report'):
            with st.spinner('Preparazione dei report…'):
                bundle = club_zip(t,l,shots,season)
            st.download_button('Scarica ZIP',bundle,f'Saudi_{season}_{end}.zip','application/zip',on_click='ignore')
elif page=='Squadre':
    a,b=st.columns([1,1])
    team=a.selectbox('Squadra',teams,key='club')
    recent=b.selectbox('Finestra nel periodo',['Tutte le gare','Ultime 3','Ultime 5','Ultime 10','Ultima gara'],key='club_window')
    count={'Ultima gara':1,'Ultime 3':3,'Ultime 5':5,'Ultime 10':10}.get(recent)
    t,l,shots,start,end=viste.club_window(t,l,shots,team,count,start,end)
    g=t[t.team.eq(team)]
    st.caption(f'{len(g)} {"gara" if len(g)==1 else "gare"} di {team} · {ui.date(g.date.min(),True)} – {ui.date(g.date.max(),True)} · Per date personalizzate usa Periodo in alto.')
    body,context,events=viste.club(t,team,l,shots,season)
    a,b=st.columns(2)
    if a.button('Report completo con mappe',icon=':material/analytics:'):
        with st.spinner('Preparazione del report di squadra…'):
            full=campo.complete(t,team,l,shots,events,average=st.session_state.get('club_basis')=='Medie per gara',lineup=st.session_state.get('club_lineup',campo.LINEUPS[0]))
        a.download_button('Scarica report completo',ui.doc(team,f'{season} · {start} – {end}',full),f'{team}_{season}_{end}_completo.html','text/html',on_click='ignore')
    if interattivo.available(season):
        if b.button('Genera report interattivo V9',icon=':material/analytics:'):
            with st.spinner('Elaborazione delle azioni e dei grafici tattici…'):
                html = interattivo.render(season,team,g.match_id)
            b.download_button('Scarica report interattivo',html,f'{team}_{season}_{end}.html','text/html',on_click='ignore')
    show(body)
    def team_pdf():
        full=campo.complete(t,team,l,shots,events,average=st.session_state.get('club_basis')=='Medie per gara',
                            lineup=st.session_state.get('club_lineup',campo.LINEUPS[0]))
        if not context.startswith(('Rendimento','Indicatori tattici')) and body not in full:
            full+='<section class="chapter">'+ui.title('Vista selezionata',context,team)+body+'</section>'
        return full
    st.caption('PDF squadra · Report completo con mappe, rosa e indicatori tattici per le gare selezionate.')
    exports(team,body,g,recent+' · '+context,extra=team_pdf)
elif page=='Partite':
    a,b = st.columns([1,2])
    team = a.selectbox('Squadra',['Tutte']+teams,key='club_match')
    games = t[t.home].iloc[::-1]
    if team!='Tutte': games = games[(games.team==team)|(games.opp==team)]
    choices = {r.match_id:f'{ui.date(r.date,True)}  ·  {r.team}  –  {r.opp}' for r in games.itertuples()}
    mid = b.selectbox('Partita',list(choices),format_func=choices.get)
    g = t[t.match_id.eq(mid)]
    body,context=viste.match(g,l[l.match_id.eq(mid)],shots[shots.match_id.eq(mid)],season)
    show(body)
    st.caption('PDF partita · Gara completa con formazioni, grafici, mappe affiancate e dettaglio degli eventuali filtri.')
    exports(choices[mid],body,g,context,extra=lambda:viste.match_report(
        g,l[l.match_id.eq(mid)],shots[shots.match_id.eq(mid)],season,body,context))
elif page=='Metriche':
    viste.metrics()
elif page=='Ranking':
    ranking(l,season,start,end)
elif page in ('Giocatori','Portieri'):
    keep=page=='Portieri'
    a,w,b,c,d = st.columns([1.25,1.35,1.15,1.05,1])
    club = a.selectbox('Squadra',['Tutte']+teams,key='filtro_club')
    scope = b.selectbox('Confronto',[ROLE] if keep else [ROLE,ALL],disabled=keep)
    unit = c.selectbox('Valori',['Per 90 minuti','Totali'])
    per90 = unit=='Per 90 minuti'
    windows={'Tutte le presenze':None,'Ultima presenza':1,'Ultime 3':3,'Ultime 5':5,'Ultime 10':10}
    recent=w.selectbox('Finestra nel periodo',list(windows),key='window_'+page)
    full_roster=l
    l=viste.player_window(t,l,windows[recent])
    maximum = int(l.groupby('player_id').minutes_played.sum().max())
    minimum = d.number_input('Minuti minimi',min_value=0,max_value=maximum,value=min(450,maximum//3//30*30) if maximum<1350 else 450,step=30)
    p = players(l,per90)
    pc,n = percentiles(p,minimum,scope)
    ids = p.index if club=='Tutte' else p.index.intersection(full_roster.loc[full_roster.team.eq(club),'player_id'])
    options = p.loc[ids].sort_values(['minutes','xg','name'],ascending=[False,False,True])
    if keep:
        options=options[options.role.eq('Portieri')]
    elif not options.empty:
        options=pd.concat([options[options.role.ne('Portieri')],options[options.role.eq('Portieri')]])
    if options.empty:
        st.info('Nessuna presenza disponibile per questo filtro.')
        st.stop()
    def display(pid):
        if pid is None: return ''
        r = p.loc[pid]
        return f'{r["name"]} · {r.team} · {int(r.minutes)}′'
    a,b = st.columns(2)
    # Ripristina gli ID validi anche quando Streamlit ricrea i selettori al cambio di gruppo.
    main_key='portiere' if keep else 'primo'
    if st.session_state.get(main_key) not in options.index:
        st.session_state.pop(main_key,None)
    else:
        st.session_state[main_key] = st.session_state[main_key]
    pid = a.selectbox('Giocatore',list(options.index),format_func=display,key=main_key)
    peer = p[p.role.eq(p.loc[pid,'role'])] if scope==ROLE else p
    peers = peer.index.drop(pid)
    if st.session_state.get('secondo') not in peers:
        st.session_state.pop('secondo',None)
    else:
        st.session_state['secondo'] = st.session_state['secondo']
    other = b.selectbox('Confronta con',list(peers),index=None,placeholder='Secondo giocatore',format_func=display,key='secondo')
    def span(i):
        games=t[t.home & t.match_id.isin(l.loc[l.player_id.eq(i),'match_id'])]
        return games.date.min(),games.date.max()
    def summary(i):
        first,last=span(i)
        dates_text=ui.date(first,True) if first==last else f'{ui.date(first,True)} – {ui.date(last,True)}'
        return f'{p.at[i,"name"]} · {int(p.at[i,"games"])} {"presenza" if p.at[i,"games"]==1 else "presenze"} · {dates_text}'
    selected=[i for i in [pid,other] if i is not None]
    details='   |   '.join(summary(i) for i in selected)
    st.caption(details)
    st.caption('Per date personalizzate usa Periodo in alto. '+('I percentili usano le ultime presenze di ciascuno nel periodo, fino al limite scelto.' if windows[recent] else 'I percentili usano tutte le presenze nel periodo.'))
    if p.loc[pid,'minutes']<minimum:
        st.warning('Giocatore sotto soglia. Mostriamo la sua posizione rispetto al gruppo, senza includerlo nel campione.')
    if n[pid]<3:
        st.info('Campione insufficiente. Scegli Tutta la lega oppure riduci la soglia minuti. Il ruolo richiede almeno una gara da titolare.')
    body,context=viste.player(p,pc,pid,n[pid],scope,minimum,unit,other,season,t,l,full_roster)
    if context=='Storico e partite':
        matches = l[l.player_id.eq(pid)].merge(t[['match_id','team_id','date','opp']],on=['match_id','team_id']).sort_values('date')
        goal_role=p.at[pid,'role']=='Portieri'
        series,labels=(['faced_ps','ps_goals'],['PSxG affrontati','Gol sugli stessi tiri']) if goal_role else (['xg','xg_npxg','goals'],['xG','npxG','Gol'])
        body+=ui.panel('Andamento','Totali cumulati',ui.trend(matches,series,labels,[ui.date(x) for x in matches.date],True))
        if goal_role:
            body+=ui.panel('Occasioni affrontate','Totali cumulati',ui.trend(matches,['faced_xg','faced_npxg'],['xG','npxG'],[ui.date(x) for x in matches.date],True))
        body+=history(pid,minimum,scope,per90,goal_role)
        keys=['faced','saves','conceded','faced_xg','faced_npxg','faced_ps','prevented'] if p.at[pid,'role']=='Portieri' else ['goals','xg','xg_npxg','psxg','buildup','xt_positive','vaep']
        body+=ui.panel('Partite','Totali per gara',ui.table(['Data','Avversaria','Min',*[LABELS[k] for k in keys]],
            [[ui.date(r.date),e(r.opp),int(r.minutes_played),*[ui.fmt(getattr(r,k)) for k in keys]] for r in matches.iloc[::-1].itertuples()],(0,1)))
    show(body)
    bounds={i:span(i) for i in selected}
    values = pd.DataFrame([dict(stagione=season,dal=bounds[i][0],al=bounds[i][1],finestra=recent,presenze=p.at[i,'games'],giocatore=p.loc[i,'name'],club=p.loc[i,'team'],minuti=p.loc[i,'minutes'],metrica=v,unita=('Rapporto' if k in RATES else unit),valore=p.loc[i,k],percentile=pc.loc[i,k],gruppo=scope,soglia=minimum,campione=n[i]) for i in selected for k,v in LABELS.items() if k not in GK or p.at[i,'role']=='Portieri'])
    st.caption('Il PDF include la panoramica, le mappe principali, la vista selezionata e, per i portieri, la card.')
    def dossier():
        parts=[]
        views=['Panoramica','Mappe principali']
        if p.at[pid,'role']=='Portieri':
            views.append('Card portiere')
        for view in views:
            if view==context:
                parts.append(body)
            else:
                parts.append(viste.player(p,pc,pid,n[pid],scope,minimum,unit,other,season,t,l,full_roster,view=view)[0])
        if context not in views:
            parts.append(body)
        return ''.join(parts)
    exports(p.loc[pid,'name'],body,values,unit+' · '+scope+' · '+context+' · '+recent+' · '+details,extra=dossier)
else:
    meta = [json.loads((DATA/s/'info.json').read_text()) for s in years]
    show(ui.title('Archivio Saudi Pro League',f'{len(years)} stagioni disponibili')+
         ui.table(['Stagione','Gare analizzate','Eventi inclusi','Escluse','Ultima partita'],
                  [[x['stagione'],x['partite'],ui.fmt(x['eventi'],0),len(x['eccezioni']),ui.date(x['ultima'],True)] for x in meta]))
    st.caption('La stagione 2019/20 in questa fonte si ferma al 13 marzo. Le gare non disputate e quelle assegnate a tavolino sono escluse.')
    with st.expander('Partite escluse dai controlli'):
        for item in meta:
            for d,h,a in item['eccezioni']:
                st.write(ui.date(d,True),' · ',h,' – ',a)
        st.caption('Controlli su punteggio, almeno 1.000 eventi, 22 titolari e disponibilità dei minuti.')
    if (ROOT/'recupero/v9').exists():
        st.subheader('Report originali del 20 dicembre 2026')
    for club,file in [('Abha V9','Abha_V9_IT.zip'),('Al Fateh V1','Al_Fateh_V1_IT.zip')]:
        path = ROOT/'recupero/v9'/file
        if path.exists(): st.download_button('Scarica '+club,path.read_bytes(),file,'application/zip',on_click='ignore')
    st.markdown('[Fonte dei Parquet · PannaData](https://github.com/peteowen1/pannadata/releases/tag/opta-latest)')

if page in ('Portieri','Giocatori','Squadre','Partite'):
    st.caption('Le mappe riportano totali. Le heatmap affiancate della partita usano una scala comune per ciascuna coppia. Il filtro minuti agisce sulle mappe e i CSV coprono le gare selezionate per data.')
    missing=int(t.sot.sum()-(full_roster if page in ('Giocatori','Portieri') else l).faced.sum())
    if missing:
        st.caption(f'Tiri nello specchio senza portiere attribuibile nel periodo · {missing}. Restano nei totali di squadra.')
with st.expander('Metodo, percentili e copertura'):
    st.markdown('''**Percentili.** P85 significa che l’85% del gruppo ha un valore minore o uguale. Servono almeno tre valori e una distribuzione non costante. I pari merito hanno lo stesso rango. I valori per 90 sono i totali divisi per i minuti e moltiplicati per 90.

**Heatmap dei tocchi.** Ogni azione sul pallone con coordinate valide conta una volta. Includiamo passaggi, dribbling, tiri, contrasti, intercetti, respinte, recuperi, controlli, perdite, duelli aerei vinti e interventi del portiere. Escludiamo cambi, falli e ricezioni stimate. I conteggi per zona sono totali delle presenze selezionate, anche nella vista per 90 minuti.

**Progressivi.** Passaggi su azione che riducono la distanza dalla porta di almeno il 25% e quella dal fondo di almeno il 10%. La versione V9 usa una soglia fissa di 20 punti di campo.

**Punti attesi.** xPt somma tre volte la probabilità di vittoria e la probabilità di pareggio calcolate dagli xG dei due club, assumendo conclusioni indipendenti.

**Portieri.** Si considerano i cambi di portiere. Le parate derivano dai tiri nello specchio non segnati, esclusi i blocchi. Gol evitati e PSxG sono riferiti agli stessi tiri. Le percentuali usano i totali del periodo. Un percentile alto indica un valore alto anche per perdite o gol subiti.

**Ruoli.** Si usa il ruolo da titolare con più minuti nel periodo. Chi ha giocato solo da subentrato è N.d. e può essere confrontato con tutta la lega. I trasferimenti sono uniti per ID Opta nella scheda individuale. Il report di squadra include solo i minuti nel club.

**xG, npxG e PSxG.** Gli npxG escludono tutti i rigori, anche se sbagliati. Modelli contestuali del progetto. PSxG usa tiri nello specchio con coordinate della porta, escludendo rigori e autogol. I totali dei tiratori non misurano il rendimento dei portieri.

**xG Buildup e xA.** Estensioni calcolate sulle azioni aperte e sui contropiedi. L’ultimo passaggio collegato al tiro entro 10 secondi e 12 metri riceve il suo xG come xA. Buildup accredita una volta per tiro i partecipanti precedenti con passaggio, dribbling o riconquista riusciti, esclusi tiratore e ultimo assistente. Le catene si interrompono con cambi di controllo, pause o nuovi possessi.

**xT.** La griglia originale 12 × 8 valuta i passaggi in gioco aperto. xT positivo somma gli incrementi. Il netto include le perdite e sottrae il valore di partenza sui passaggi sbagliati. La colonna xT netto V9 riproduce la griglia ricostruita del report originale, che poteva dare credito anche a passaggi falliti.

**VAEP.** Variazione della probabilità di segnare e di non subire gol sul campione di azioni valutabili. I valori storici sono retrospettivi, anche su stagioni presenti nell’addestramento.

**Pressione.** BDP confronta la precisione avversaria nei primi due terzi con quella delle altre partite della stessa stagione, anche fuori dal periodo selezionato. PPDA divide i passaggi riusciti avversari nella zona di costruzione per le azioni difensive avanzate. Le 58 metriche di squadra sono medie per gara sui valori disponibili.''')
