"""Viste condivise tra squadra, partita e calciatore."""
import pandas as pd
import streamlit as st
import campo as c
import report as ui
from analytics import players,TEAM_LABELS,LABELS,META
from indicatori import FAMILIES,GK,catalog


def direction(d,team_id,own):
    return d[d.team_id.eq(team_id)==own]


def filter_clock(d,key):
    a,b=st.columns([1,2])
    half=a.selectbox('Frazione',['Intera gara','Primo tempo','Secondo tempo'],key=key+'half')
    if half!='Intera gara':d=d[d.period_id.eq(1 if half=='Primo tempo' else 2)]
    low=int(d.minute.min()) if half=='Secondo tempo' and len(d) else 0
    high=max(low+1,int(d.minute.max()) if len(d) else 90)
    left,right=b.slider('Minuti inclusi',low,high,(low,high),key=key+'minute'+half,format='%d′')
    return d[d.minute.between(left,right)],f'{half} · {left}′–{right}′'


def lineup_mode(key):
    return st.selectbox('Giocatori in passmap',c.LINEUPS,key=key+'_lineup',
        help='Solo titolari include i passaggi tra titolari anche dopo i cambi. Fino al primo cambio interrompe la mappa al primo cambio di ciascuna squadra, gara per gara.')


def pass_view(z,l,key,pid=None):
    mode=lineup_mode(key)
    z=c.select_lineup(z,l,mode)
    a,b=st.columns([2,1])
    kind=a.selectbox('Tipo di passaggio',list(c.FILTERS),key=key+'kind')
    result=b.selectbox('Esito',['Tutti','Riusciti','Falliti'],key=key+'result')
    sender=receiver=None
    if pid is None:
        a,b=st.columns(2)
        names=l.drop_duplicates('player_id').set_index('player_id').player_name.to_dict()
        def person(i):return names.get(i,'Tutti')
        sender=a.selectbox('Passatore',[None]+sorted(set(z.player_id.dropna())&names.keys(),key=person),format_func=person,key=key+'sender')
        receiver=b.selectbox('Destinatario stimato',[None]+sorted(set(z.receiver.dropna())&names.keys(),key=person),format_func=person,key=key+'receiver')
    return c.passes(z,l,pid,kind,result,sender,receiver),mode+' · '+kind+' · '+result


def player_window(t,l,count):
    if not count:return l
    dates=t.drop_duplicates('match_id').set_index('match_id').date
    rows=l.assign(_date=l.match_id.map(dates)).sort_values('_date',kind='stable')
    recent=rows.groupby('player_id',sort=False).tail(count).drop(columns='_date').copy()
    # Se ci sono solo ingressi dalla panchina, usa il ruolo nel periodo per il confronto.
    missing=set(recent.player_id)-set(recent.loc[recent.role.ne('N.d.'),'player_id'])
    if missing:
        known=l[l.player_id.isin(missing)&l.role.ne('N.d.')]
        minutes=known.groupby(['player_id','role']).minutes_played.sum().reset_index()
        roles=minutes.sort_values('minutes_played').drop_duplicates('player_id',keep='last').set_index('player_id').role
        recent['role']=recent.player_id.map(roles).fillna(recent.role)
    return recent


def club_window(t,l,shots,team,count,start,end):
    if not count:return t,l,shots,start,end
    selected=t[t.team.eq(team)].sort_values('date').tail(count)
    start,end=selected.date.min(),selected.date.max()
    # Mantiene tutte le gare di lega nello stesso intervallo per i confronti.
    t=t[t.date.between(start,end)]
    return t,l[l.match_id.isin(t.match_id)],shots[shots.match_id.isin(t.match_id)],start,end


def club(t,team,l,shots,season):
    g=t[t.team.eq(team)]
    tid=g.team_id.iat[0]
    roster=l[l.team.eq(team)]
    d=c.read_field(season,g.match_id,l)
    groups=['Rendimento','Moduli e reti',*c.VIEWS[1:],'Rosa per 90','Indicatori tattici']
    a,b=st.columns([2,1])
    view=a.selectbox('Analisi',groups,key='analysis_team')
    own=True
    if view in c.VIEWS[1:]:
        own=b.selectbox('Prospettiva',['A favore','Avversari'],key='side_team')=='A favore'
    z=direction(d,tid,own)
    caption=view+' · '+('A favore' if own else 'Avversari')
    if view=='Rendimento':
        basis=b.selectbox('Indicatori in alto',['Totali','Medie per gara'],key='club_basis')
        out=ui.squad(t,team,players(roster,False),shots,short=True,average=basis=='Medie per gara')
        return out+ui.six_panel([(team,roster)],average=basis=='Medie per gara')+c.comparison(g,t,d,tid),view+' · '+basis,d
    if view=='Moduli e reti':
        shape=b.selectbox('Assetto iniziale',['Tutti']+sorted(g.shape_start.dropna().unique()))
        gg=g if shape=='Tutti' else g[g.shape_start==shape]
        mode=lineup_mode('club')
        v=c.select_lineup(z[z.match_id.isin(gg.match_id)&z.open_pass],roster,mode)
        return ui.title(team,f'{len(gg)} gare · assetto stimato dai titolari',shape)+ui.grid(
            ui.panel('Rete di passaggi',mode,c.network(v,roster)),
            ui.panel('Passaggi progressivi','Riusciti per giocatore',c.ranks(v[v.prog&v.ok])))+ui.panel('Gare incluse','',ui.table(['Data','Avversaria','Modulo','Risultato'],[[ui.date(r.date),ui.e(r.opp),ui.e(r.shape_start),f'{r.gf}–{r.ga}'] for r in gg.itertuples()])),view+' · '+shape+' · '+mode,d
    if view=='Rosa per 90':
        minimum=b.number_input('Minuti minimi',0,4000,270,30,key='roster_min')
        return c.roster(roster,minimum),view,d
    if view=='Indicatori tattici':
        return ui.title(team,'Medie per gara nel periodo')+ui.tactical(g.mean(numeric_only=True),t.mean(numeric_only=True),'Lega'),view,d
    z,clock=filter_clock(z,'club')
    if view=='Piazzati':
        return ui.title(team,clock,caption)+c.deadballs(z),caption+' · '+clock,d
    if view=='Passaggi':
        charts,selection=pass_view(z,l,'club')
        caption+=' · '+selection
    else:
        charts=c.SECTIONS[view](z)
        target={'Valore e Buildup':('xplus','xT positivo'),'Dribbling e conduzioni':('dribble','Dribbling tentati'),
                'Difesa':('defence','Interventi difensivi'),'Tiri e porta':('xg','xG'),'Transizioni':('high_loss','Perdite alte')}[view]
        if view=='Tiri e porta':
            charts+=ui.grid(ui.panel('xG','Primi 8',c.ranks(z,'xg')),ui.panel('npxG','Primi 8',c.ranks(z,'xg_npxg')))
            charts+=ui.panel('VAEP','Contributi netti del periodo',c.ranks(z,'vaep'))
        else:
            charts+=ui.grid(ui.panel(target[1],'Primi 8',c.ranks(z,target[0])),ui.panel('VAEP','Contributi netti del periodo',c.ranks(z,'vaep')))
    return ui.title(team,clock,caption)+charts,caption+' · '+clock,d


def match_pass_filters(sides,roster):
    a,b=st.columns([2,1])
    kind=a.selectbox('Tipo di passaggio',list(c.FILTERS),key='match_kind')
    result=b.selectbox('Esito',['Tutti','Riusciti','Falliti'],key='match_result')
    filters=[]
    with st.expander('Filtra per passatore o destinatario'):
        for col,(tid,name,z) in zip(st.columns(2),sides):
            col.markdown('**'+name+'**')
            names=roster[roster.team_id.eq(tid)].set_index('player_id').player_name.to_dict()
            def select(field,label):
                options=sorted(set(z[field].dropna())&names.keys(),key=names.get)
                return col.selectbox(label,[None,*options],format_func=lambda x,m=names:m.get(x,'Tutti'),key=f'match_{field}_{tid}')
            filters.append(dict(kind=kind,result=result,sender=select('player_id','Passatore'),receiver=select('receiver','Destinatario stimato')))
    return filters,kind+' · '+result


def paired_maps(sides,roster,view,filters=None):
    """Appaia lo stesso grafico e normalizza ciascuna coppia sulla stessa scala."""
    peak=0
    if view=='Passaggi':
        for (_,_,z),f in zip(sides,filters):
            counts=c.involvement(c.pass_filter(z,**f))
            if len(counts):peak=max(peak,counts.max())
    rendered=[]
    densities=[]
    for i,(_,name,z) in enumerate(sides):
        layers=[]
        def heat(*args,**kwargs):
            layers.append(c.density(*args,**kwargs))
            return f'__heat_{len(layers)-1}__'
        layout=dict(layout=lambda *items:list(items),make=lambda *args:args,heat=heat)
        if view=='Passaggi':
            charts=c.passes(z,roster,**filters[i],peak=peak,**layout)
        else:
            charts=c.SECTIONS[view](z,**layout)
        rendered.append(charts)
        densities.append(layers)
    peaks=[max((abs(x[1]).max() for x in pair if x is not None),default=0) for pair in zip(*densities,strict=True)]
    out='<div class="paired">'
    for pair in zip(*rendered,strict=True):
        if pair[0][0] in ('Corner','Punizione','Punizione diretta'):
            for i,(_,hint,body) in enumerate(pair):
                out+=f'<div class="corner-team">{ui.panel(pair[0][0]+" · "+sides[i][1],hint,body)}</div>'
            continue
        out+=f'<div class="match-label">{ui.e(pair[0][0])}</div>'
        for i,(_,hint,body) in enumerate(pair):
            for j,limit in enumerate(peaks):
                token=f'__heat_{j}__'
                if token in body:body=body.replace(token,c.draw_heat(densities[i][j],limit))
            out+=f'<div class="panel"><div class="head"><b class="club-tag">{ui.e(sides[i][1])}</b><small>{ui.e(hint)}</small></div><div class="chart-body">{body}</div></div>'
    return out+'</div>'


def match(g,roster,shots,season,*,view=None,events=None,show_score=True):
    h,a=g.sort_values('home',ascending=False).iloc
    teams=[(h.team_id,h.team),(a.team_id,a.team)]
    d=events if events is not None else c.read_field(season,g.match_id.unique(),roster)
    views=['Andamento',*c.VIEWS[1:],'Formazioni e valori','Indicatori tattici']
    view=view or st.selectbox('Analisi partita',views,key='match_view')
    heading=f'<div class="match"><div class="name">{ui.e(h.team)}</div><div class="score">{h.gf} – {a.gf}</div><div class="name">{ui.e(a.team)}</div></div>'
    if not show_score:heading=''
    if view=='Andamento':
        rows=[[ui.TEAM_LABELS[k],ui.fmt(h[k]),ui.fmt(a[k])] for k in ['shots','sot','xg','xg_npxg','psxg','xt_positive','xt_net','vaep','ppda','bdp']]
        shots=ui.with_fixtures(shots,g)
        maps='<div class="match-pair">'+''.join(ui.panel(r.team,ui.shot_summary(shots[shots.team_id==r.team_id]),ui.pitch(shots[shots.team_id==r.team_id])) for r in (h,a))+'</div>'
        return heading+c.races(d,teams)+maps+ui.six_panel([(name,roster[roster.team_id.eq(i)]) for i,name in teams])+ui.panel('Confronto','Gara completa',ui.table(['Metrica',ui.e(h.team),ui.e(a.team)],rows)),view
    if view=='Indicatori tattici':return heading+ui.tactical(h,a,a.team,own=h.team),view
    if view=='Formazioni e valori':
        panels=[]
        for i,name in teams:
            r=roster[roster.team_id==i].sort_values(['is_starter','minutes_played'],ascending=False)
            rows=[[ui.e(j.player_name),int(j.minutes_played),int(j.prog_ok),ui.fmt(j.xg),ui.fmt(j.xg_npxg),ui.fmt(j.xt_positive),ui.fmt(j.vaep)] for j in r.itertuples()]
            panels.append(ui.panel(name,'Titolari e subentrati',ui.table(['Giocatore','Min','Progr.','xG','npxG','xT+','VAEP'],rows)))
        return heading+'<div class="match-pair">'+''.join(panels)+'</div>',view
    chosen,clock=filter_clock(d,'match')
    sides=[(i,name,chosen[chosen.team_id==i]) for i,name in teams]
    caption=view+' · '+clock
    filters=None
    if view=='Passaggi':
        mode=lineup_mode('match')
        sides=[(i,name,c.select_lineup(z,roster,mode)) for i,name,z in sides]
        filters,sel=match_pass_filters(sides,roster)
        caption+=' · '+mode+' · '+sel
        for (tid,name,_),selection in zip(sides,filters):
            names=roster[roster.team_id.eq(tid)].set_index('player_id').player_name.to_dict()
            if selection['sender'] is not None or selection['receiver'] is not None:
                caption+=f" · {name} · {names.get(selection['sender'],'Tutti')} → {names.get(selection['receiver'],'Tutti')}"
    charts=paired_maps(sides,roster,view,filters)
    return heading+f'<div class="scope-label">{ui.e(caption)}</div>'+charts,caption


def match_report(g,roster,shots,season,body,context):
    """Tutte le viste della gara, più il dettaglio se la selezione è filtrata."""
    events=c.read_field(season,g.match_id.unique(),roster)
    teams=g.sort_values('home',ascending=False)
    sides=[(r.team_id,r.team,events[events.team_id.eq(r.team_id)]) for r in teams.itertuples()]
    parts=[]
    for view in ['Andamento','Formazioni e valori','Indicatori tattici',*c.VIEWS[1:]]:
        if view not in c.VIEWS:
            section=match(g,roster,shots,season,view=view,events=events,show_score=view=='Andamento')[0]
            if view=='Andamento':
                parts.append(section)
                continue
        else:
            section=paired_maps(sides,roster,view,[{},{}] if view=='Passaggi' else None)
        scope='Tutti su azione · Con sostituzioni' if view=='Passaggi' else 'Gara completa'
        parts.append('<section class="chapter">'+ui.title(view,scope,'Analisi partita')+section+'</section>')
        if context.startswith(view+' · ') and section not in body:
            parts.append('<section class="chapter">'+ui.title(view,'','Selezione filtrata')+body+'</section>')
    return ''.join(parts)


def player(p,pc,pid,n,scope,minimum,unit,other,season,t,l,full_roster=None,*,view=None):
    who=p.loc[pid]
    is_gk=who.role=='Portieri'
    views=['Panoramica']+(['Card portiere'] if is_gk else [])+['Mappe principali',*c.VIEWS[1:],'Storico e partite']
    view=view or st.selectbox('Analisi giocatore',views,key='player_view_'+str(is_gk))
    if view=='Panoramica':
        selected=[pid] if other is None else [pid,other]
        touches=c.touch_panels(season,l,p,selected)
        body=ui.profile(p,pc,pid,n,scope,minimum,unit,other,touches=touches)
        if other is not None:
            rows=[[ui.e(LABELS[k]),ui.fmt(p.at[pid,k]),ui.fmt(pc.at[pid,k],0),ui.fmt(p.at[other,k]),ui.fmt(pc.at[other,k],0)] for k in LABELS if k not in GK or is_gk]
            body+=ui.panel('Confronto diretto',unit,ui.table(['Metrica',ui.e(who['name']),'P',ui.e(p.at[other,'name']),'P'],rows))
        return body,view
    played=l[l.player_id==pid]
    ids=played.match_id.unique()
    roster=l if full_roster is None else full_roster
    d=c.read_field(season,ids,roster)
    z=d[d.player_id==pid]
    caption=view
    if view=='Piazzati':
        mode=st.selectbox('Ruolo sui piazzati',['Battuti dal giocatore','Conclusi dal giocatore','Tutte le partecipazioni'],key='piece_role')
        starts=d[d.piece.notna()]
        if mode=='Battuti dal giocatore':
            z=starts[starts.player_id.eq(pid)]
        else:
            role='shooters' if mode=='Conclusi dal giocatore' else 'people'
            z=starts[starts.piece.map(lambda play: pid in play[role]).astype(bool)]
        caption+=' · '+mode
        intro_note='<small>'+mode+' · I valori si riferiscono alle sequenze complete selezionate, inclusi i compagni.</small>'
    intro=ui.title(who['name'],f'{who.team} · {who.role} · {int(who.minutes)} minuti',view)
    if view=='Card portiere':
        body=intro+ui.panel('Rendimento in porta',unit+' · percentili tra portieri','')+c.keeper(d,pid,who,pc.loc[pid],unit)
        body+=ui.grid(*[scorecard(p,pc,pid,other,keys,name) for keys,name in [(GK,'Portieri'),(FAMILIES['Riprese di gioco'],'Riprese di gioco')]])
    elif view=='Mappe principali':
        body=intro
        shots=z[z.shot&~z.own]
        body+=ui.grid(ui.panel('Mappa dei tiri',ui.shot_summary(shots),ui.pitch(shots) if len(shots) else c.EMPTY),
            ui.panel('Porta · PSxG','Rigori esclusi',c.goal(shots)),
            ui.panel('xT positivo','Origine dei passaggi',c.heat(z,'xplus')),
            ui.panel('VAEP netto','Tutte le azioni',c.heat(z,'vaep',signed=True)),
            ui.panel('xG Buildup','Contributi precedenti al tiro',c.heat(z[z.build],'buildup',c.TEAL)),
            ui.panel('Progressivi riusciti','Doppia soglia',c.arrows(z[z.prog&z.ok])))
        keys=['xg','xg_npxg','psxg','buildup','xa','prog_ok','xt_positive','vaep','takeons','recoveries','interceptions']
        body+=scorecard(p,pc,pid,other,keys,'Profilo sintetico')
    elif view=='Storico e partite':
        return intro,view
    elif view=='Passaggi':
        own=d.merge(played[['match_id','team_id']],how='inner',on=['match_id','team_id'])
        filt,clock=filter_clock(own,'player')
        charts,sel=pass_view(filt,roster,'player',pid)
        caption+=' · '+clock+' · '+sel
        body=intro+charts
    else:
        filt,clock=filter_clock(z,'player')
        caption+=' · '+clock
        body=intro+(intro_note if view=='Piazzati' else '')+c.SECTIONS[view](filt)
    if other is not None and view in ['Mappe principali','Card portiere']:
        keys=GK if view=='Card portiere' else keys
        rows=[[ui.e(LABELS[k]),ui.fmt(p.loc[pid,k]),ui.fmt(pc.loc[pid,k],0),ui.fmt(p.loc[other,k]),ui.fmt(pc.loc[other,k],0)] for k in keys if k not in GK or is_gk]
        body+=ui.panel('Confronto diretto',unit,ui.table(['Metrica',ui.e(who['name']),'P',ui.e(p.loc[other,'name']),'P'],rows))
    return body,caption


def scorecard(p,pc,pid,other,keys,name):
    rows=''
    for k in keys:
        v=pc.loc[pid,k]
        br=ui.bar(v,pc.loc[other,k] if other is not None else None)
        score='P'+ui.fmt(v,0) if pd.notna(v) else '—'
        rows+=f'<div class="metric-row"><div>{ui.e(LABELS[k])}</div><div>{ui.fmt(p.loc[pid,k])}</div>{br}<div>{score}</div></div>'
    return ui.panel(name,'Valore e percentile',rows)


def metrics():
    df=catalog()
    st.subheader(f'{len(df)} metriche individuali')
    st.caption('Totali o per 90 minuti. Percentuali e medie sono calcolate sui totali del periodo. Un trattino indica un dato non applicabile o un denominatore assente.')
    a,b=st.columns(2)
    group=a.selectbox('Area',['Tutte',*FAMILIES])
    term=b.text_input('Cerca una metrica',placeholder='Es. progressivi, xG, Buildup')
    show=df if group=='Tutte' else df[df.Area.eq(group)]
    if term:show=show[show.apply(lambda x:term.casefold() in ' '.join(x).casefold(),axis=1)]
    st.dataframe(show[['Area','Metrica','Calcolo','Unità']],width='stretch',hide_index=True,height=470,column_config={'Calcolo':st.column_config.TextColumn(width='large')})
    st.download_button('Scarica catalogo completo',df.to_csv(index=False,sep=';').encode('utf-8-sig'),'Metriche.csv','text/csv',on_click='ignore')
    st.caption('Un blocco viene attribuito al difensore solo con un abbinamento univoco tra tiro e intervento. Alcuni tiri murati restano disponibili solo dal lato di chi calcia.')
    st.subheader('Indicatori di squadra')
    st.write('Punti attesi da distribuzione dei gol sui singoli xG, ipotizzando tiri indipendenti. Assetto iniziale stimato dai ruoli dei titolari. Costruzioni da almeno cinque passaggi riusciti con origine nei primi 40 metri su 100.')
    st.dataframe(pd.DataFrame([{'Area':area,'Metrica':TEAM_LABELS[k],'Codice':k} for area,(_,keys) in zip(ui.GROUPS,META['groups']) for k in keys]),hide_index=True,width='stretch')
    st.info('Limiti del feed · GPV, corse senza palla, linee avversarie superate, sprint, distanze atletiche e pressioni da tracking richiedono dati posizionali aggiuntivi. Reazioni entro 6 secondi, ricezioni, assist su azione e conduzioni sono stime da eventi.')
