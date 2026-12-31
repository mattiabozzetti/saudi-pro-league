"""Blocchi condivisi tra Streamlit e report HTML autonomi."""
from html import escape
from datetime import datetime
import math
import numpy as np
import pandas as pd
from analytics import ROOT, META, TEAM_LABELS, LABELS, GROUPS, FAMILIES, standings, with_npxga, CLUB_LABELS, RATES

BLUE,GRAY,ORANGE = '#1783b3','#869da9','#ca754a'
CSS = '\n'.join((ROOT/'styles'/f).read_text() for f in ['theme.css','layout.css','saudi.css'])
MARK = '''<div class="mast"><svg width="37" height="37" viewBox="0 0 40 40"><rect width="40" height="40" rx="8" fill="#147fac"/><g stroke="white" fill="none" stroke-width="1.5"><rect x="6" y="10" width="28" height="20" rx="1"/><path d="M20 10v20M6 16h5v8H6m28-8h-5v8h5"/><circle cx="20" cy="20" r="4.3"/></g></svg><div class="league">Saudi Pro League</div></div>'''


def e(x):
    return escape(str(x))


def fmt(v,n=2,sign=False):
    if pd.isna(v): return '—'
    return format(v,('+' if sign else '')+f',.{n}f').translate(str.maketrans(',.','.,')).replace('-','−')


def date(s,year=False):
    return datetime.fromisoformat(str(s)[:10]).strftime('%d/%m/%Y' if year else '%d/%m')


def wrap(s):
    return '<div class="spl">'+s+'</div>'


def doc(title,sub,body):
    css = CSS[CSS.index(':root'):]
    return ('<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(title)}</title><style>{css}body{{margin:auto;max-width:1260px;padding:3vw}}</style>'
            '<body>'+wrap(MARK+f'<div class="section muted">{e(title)} · {e(sub)}</div>'+body+
            '<div class="section muted">Fonte · PannaData, eventi Opta e formazioni. Modelli del progetto Saudi League. Dati retrospettivi. xT su griglia originale 12 × 8.</div>')+'</body></html>')


def title(name,sub='',tag=''):
    return f'<div class="identity"><div><div class="tag">{e(tag)}</div><div class="name">{e(name)}</div></div><div class="muted">{e(sub)}</div></div>'


def kpis(items):
    return f'<div class="kpis" style="--n:{len(items)}">'+''.join(
        f'<div class="kpi"><div class="k">{e(k)}</div><div class="num">{e(v)}</div><small>{e(d)}</small></div>'
        for k,v,d in items)+'</div>'


def panel(name,hint,body):
    return f'<div class="panel"><div class="head"><b>{e(name)}</b><small>{e(hint)}</small></div>{body}</div>'


def grid(*items,wide=False):
    return '<div class="'+('asym' if wide else 'grid')+'">'+''.join('<div>'+item+'</div>' for item in items)+'</div>'


def table(head,rows,left=(0,),points=(),ranks=()):
    def line(vals,cell):
        buf = []
        for i,v in enumerate(vals):
            css = 'left' if i in left else 'points' if i in points else 'rank' if i in ranks else ''
            buf.append(f'<{cell} class="{css}">{v}</{cell}>')
        return '<tr>'+''.join(buf)+'</tr>'
    return '<div class="scroll"><table><thead>'+line(head,'th')+'</thead><tbody>'+''.join(line(row,'td') for row in rows)+'</tbody></table></div>'


def delta(x,n=2):
    return '<span class="'+('up' if x>0 else 'down' if x<0 else '')+'">'+fmt(x,n,True)+'</span>'


def legend(*items):
    return '<div class="legend">'+''.join(f'<span><i class="dot" style="background:{c}"></i>{e(v)}</span>' for c,v in items)+'</div>'


def trend(values,keys,labels,ticks,cumulative=False,step=False):
    series = np.array([values[k].to_numpy(dtype=float) for k in keys])
    if cumulative:
        series = np.cumsum(series,axis=1)
    n = len(ticks)
    low = min(0,math.floor(series.min()))
    high = max(1,math.ceil(series.max()))
    X = lambda i: 36+426*i/max(n-1,1)
    Y = lambda v: 187-163*(v-low)/(high-low)
    out = '<svg class="viz" viewBox="0 0 485 220" role="img" aria-label="Andamento per gara">'
    for v in np.linspace(low,high,5):
        out+=f'<path d="M36 {Y(v)}H462" stroke="#dfe9ee" stroke-dasharray="3,3"/><text x="27" y="{Y(v)+4}" text-anchor="end" fill="#69818e">{fmt(v,0 if high%4==0 else 1)}</text>'
    for i in np.unique(np.linspace(0,n-1,min(6,n),dtype=int)):
        out+=f'<text x="{X(i)}" y="208" text-anchor="middle" fill="#647b88">{e(ticks[i])}</text>'
    colors=[BLUE,ORANGE] if len(keys)==2 else [BLUE,'#008778',ORANGE]
    for j,color in enumerate(colors):
        path = ''
        dots = ''
        for i,v in enumerate(series[j]):
            x,y = X(i),Y(v)
            path+=f'M{x} {y}' if not i else f'H{x}V{y}' if step else f'L{x} {y}'
            dots+=f'<circle cx="{x}" cy="{y}" r="{3.6 if n<24 else 2.2}" fill="{color}" stroke="white"><title>{e(ticks[i])} · {e(labels[j])} {fmt(v)}</title></circle>'
        if not j:
            out+=f'<path d="{path}V{Y(0)}H36Z" fill="{color}" opacity=".06"/>'
        dash=' stroke-dasharray="6 4"' if labels[j].startswith('npxG') else ''
        out+=f'<path d="{path}" stroke="{color}" stroke-width="2.5" stroke-linejoin="round" fill="none"{dash}/>'+dots
    return out+'</svg>'+legend(*zip(colors,labels))


def with_fixtures(events,t):
    matches=t[t.home].drop_duplicates('match_id')
    labels={r.match_id:f'{r.team} – {r.opp} · {date(r.date,True)}' for r in matches.itertuples()}
    return events.assign(fixture=events.match_id.map(labels))


def shot_summary(shots):
    np_total=shots.loc[shots.context.ne('penalty'),'xg'].sum()
    return f'{len(shots)} tiri · {fmt(shots.xg.sum())} xG · {fmt(np_total)} npxG'


def shot_tip(r,x,y,radius,w,h):
    # Disegna il dettaglio dentro lo stesso SVG anche quando il browser rimuove i title.
    name=str(r.player_name or 'N.d.')
    game=getattr(r,'fixture','')
    goal='Gol' if r.type_id==16 else 'In porta' if r.sot else 'Tiro'
    lines=[f'{name} · {r.minute}′ · {goal}']
    if pd.notna(game) and game:lines.append(str(game))
    np_value='escluso' if getattr(r,'penalty',False) or getattr(r,'context','')=='penalty' else fmt(r.xg)
    lines.append(f'xG {fmt(r.xg)} · npxG {np_value} · PSxG {fmt(r.psxg)}')
    width=min(w-12,max(206,7.2*max(map(len,lines))+24))
    height=20*len(lines)+15
    left=max(6,min(w-width-6,x-width/2))
    top=y-height-radius-7 if y>height+radius+9 else min(h-height-4,y+radius+7)
    text=''
    for i,line in enumerate(lines):
        length=f' textLength="{width-22}" lengthAdjust="spacingAndGlyphs"' if len(line)*7.2>width-22 else ''
        text+=f'<text x="{left+11:.1f}" y="{top+20+i*20:.1f}"{length} style="fill:white;font-size:13px;font-weight:{600 if not i else 400}">{e(line)}</text>'
    return (f'<g class="shot-point" tabindex="0" role="img" aria-label="{e(" · ".join(lines))}">'
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{max(5,radius):.2f}" fill="transparent"/>'
            f'<g class="shot-detail"><rect x="{left:.1f}" y="{top:.1f}" width="{width:.1f}" height="{height}" rx="7" fill="#123548" opacity=".97"/>{text}</g></g>')


def pitch(shots):
    # Mezzo campo verticale, porta a nord. Include le conclusioni dalla propria metà.
    out = '''<svg class="viz" viewBox="0 0 470 328" role="img" aria-label="Posizione dei tiri"><rect x="0" y="0" width="470" height="328" rx="5" fill="#f3f8fa"/>
    <g stroke="#9cb5bf" stroke-width="1.3" fill="none"><path d="M17 321V16H453V321M106 16V122H364V16M176 16V51H294V16M211 16V6H259V16M17 321H453M176 321A59 59 0 0 1 294 321M188 122Q235 172 282 122"/><circle cx="235" cy="86" r="1.8" fill="#9cb5bf"/></g>'''
    targets=[]
    for r in shots.dropna(subset=['x','y']).sort_values('xg',ascending=False).itertuples():
        x,y = 17+(100-r.y)*4.36, min(315,16+(100-r.x)*6.73)
        goal = r.type_id==16
        color = ORANGE if goal else BLUE
        radius=3+10*math.sqrt(max(0,r.xg))
        out+=f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius:.1f}" fill="{color}" fill-opacity="{.94 if goal else .34}" stroke="{color}" stroke-width="1.1"/>'
        targets.append(shot_tip(r,x,y,radius,470,328))
    out+=''.join(targets)
    return out+'</svg>'+legend((BLUE,'Tiro'),(ORANGE,'Gol'),(GRAY,'Dimensione per xG'))+('<small>Tiri da oltre metà campo sul bordo inferiore.</small>' if shots.x.lt(55).any() else '')


def bar(v,mark=None):
    line = f'<em style="left:{mark:.1f}%"></em>' if mark is not None and pd.notna(mark) else ''
    return f'<div class="bar-track"><div class="bar-fill" style="width:{v if pd.notna(v) else 0:.2f}%"></div>{line}</div>'


def club_strip(values, selected):
    """Coordinate lineari per metrica. Il tooltip include anche i punti sovrapposti."""
    values = values.dropna().sort_values(kind='stable')
    if values.empty:
        return '—'
    low, high = values.iloc[0], values.iloc[-1]
    positions = {team: 50 if high == low else 4+92*(v-low)/(high-low)
                 for team,v in values.items()}
    dots = []
    for team,x in positions.items():
        # Su una riga stretta più squadre possono occupare lo stesso pixel.
        near = [i for i,y in positions.items() if i!=team and abs(y-x)<3.5]
        tip = ''.join(f'<span>{e(i)} <b>{fmt(values[i])}</b></span>' for i in [team,*near])
        active = ' chosen' if team==selected else ''
        side = ' tip-right' if x<35 else ' tip-left' if x>65 else ''
        dots.append(f'<span class="club-dot{active}{side}" tabindex="0" role="img" '
                    f'aria-label="{e(team)} · {fmt(values[team])}" style="left:{x:.3f}%">'
                    f'<span class="club-tip" aria-hidden="true">{tip}</span></span>')
    return '<div class="club-track">'+''.join(dots)+'</div>'


def comparison_rows(means, keys, selected=None):
    rows = []
    for k in keys:
        v = means[k]
        club = fmt(v.get(selected,np.nan)) if selected is not None else '—'
        rows.append(f'<tr><th scope="row">{e(CLUB_LABELS[k])}</th><td class="points">{club}</td>'
                    f'<td>{club_strip(v,selected)}</td><td>{fmt(v.mean())}</td></tr>')
    return ('<table class="club-plot"><thead><tr><th>Indicatore</th><th>Club</th>'
            '<th>Distribuzione</th><th>Lega</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>')


def league_comparison(means, groups, selected=None, family='Sintesi'):
    panels = []
    seen = set()
    for name,keys in groups.items():
        if family!='Tutte le metriche' and name!=family:
            continue
        keys = [k for k in keys if k not in seen]
        if not keys:
            continue
        seen.update(keys)
        title_text = 'Confronto con la lega' if name=='Sintesi' else name
        hint = 'Medie per gara · dal minimo al massimo'
        if selected is not None:
            hint = f'{selected} · {hint}'
        panels.append(panel(title_text,hint,comparison_rows(means,keys,selected)))
    return ''.join(panels)


def leaders(p,k,n=5,per90=False):
    """Classifica a punti. I pari merito all'ultimo posto restano visibili."""
    ordered = p.dropna(subset=[k]).sort_values([k,'minutes','name'],ascending=[False,False,True])
    if len(ordered)>n and ordered.iloc[n-1][k]==0 and ordered[k].max()>0:
        ordered=ordered[ordered[k]>0]
    top = ordered.nlargest(n,k,keep='all')
    if top.empty or (ordered[k]==0).all():
        return '<div class="blank">Nessun valore diverso da zero nel periodo</div>'
    low,high = min(0,top[k].min()),max(0,top[k].max())
    span = high-low or 1
    zero = 100*(0-low)/span
    ranks = top[k].rank(ascending=False,method='min')
    rows = []
    for pid,row in top.iterrows():
        val = row[k]
        pos = 100*(val-low)/span
        num = fmt(val,0 if not per90 and k not in RATES and float(val).is_integer() and k in ('goals','assists','shots','sot','prog_ok','takeons','saves','np_goals') else 2)
        rows.append(f'<div class="leader-row"><span>{int(ranks.at[pid])}</span>'
                    f'<div class="pname">{e(row["name"])}<small>{e(row.team)} · {row.minutes:.0f}′</small></div>'
                    f'<div class="leader-axis"><i style="left:{min(zero,pos):.3f}%;width:{abs(pos-zero):.3f}%"></i>'
                    f'<b style="left:{pos:.3f}%"></b></div><strong>{num}</strong></div>')
    return '<div class="leader-list">'+''.join(rows)+'</div>'


def league(t,p):
    a = standings(t)
    count = len(t)//2
    forms = {team:'<div class="forms">'+''.join(f'<i class="{["s","p","","v"][r.points]}" title="{date(r.date)} · {e(r.opp)} {r.gf}–{r.ga}"></i>' for r in z.tail(5).itertuples())+'</div>' for team,z in t.groupby('team')}
    rows = [[r.rank,e(r.team),r.games,r.points,fmt(r.xp,1),f'{r.gf}–{r.ga}',fmt(r.xg,1),fmt(r.xg_npxg,1),fmt(r.xga,1),fmt(r.npxga,1),delta(r.xgd,1),forms[r.team]] for r in a.itertuples()]
    ranked = table(['#','Squadra','G','Pt','xPt','GF–GS','xG','npxG','xGA','npxGA','Δ xG','Forma'],rows,(1,),(3,),(0,))
    ranked+=legend((BLUE,'Vittoria'),('#ccd8de','Pareggio'),('#d8926d','Sconfitta'))
    ranked+='<small>Ordine per punti, differenza reti e gol fatti nelle gare incluse. Forma da sinistra a destra.</small>'
    # Le gare rinviate rendono irregolare la giornata. Il raggruppamento per data evita l’uso di turni stimati.
    bydate = t.groupby('date').agg(gf=('gf','sum'),xg=('xg','sum'),xg_npxg=('xg_npxg','sum'),num=('match_id','nunique'))
    chart = trend(bydate,['xg','xg_npxg','gf'],['xG','npxG','Gol'],[date(x) for x in bydate.index],True)
    items = [('Partite',str(count),f'{len(a)} squadre'),('Gol',fmt(t.gf.sum(),0),f'{fmt(t.gf.sum()/count)} per gara'),
             ('xG',fmt(t.xg.sum(),1),f'{fmt(t.xg.sum()/count)} per gara'),('npxG',fmt(t.xg_npxg.sum(),1),f'{fmt(t.xg_npxg.sum()/count)} per gara'),('Tiri',fmt(t.shots.sum(),0),f'{fmt(100*t.sot.sum()/max(1,t.shots.sum()),1)}% nello specchio'),
             ('Giocatori',str(len(p)),'Con minuti in campo')]
    overview=grid(panel('Classifica','Ultime 5 gare nella colonna Forma',ranked),
        panel('Gol e occasioni','Cumulati per data',chart),wide=True)
    return kpis(items)+overview


def profile_groups(keeper):
    if not keeper:
        return {k:v for k,v in FAMILIES.items() if k!='Portieri'}
    groups={
        'Parate e rendimento':['faced','saves','save_pct','box_faced','conceded','clean_sheet','penalties_faced','penalties_saved'],
        'Qualità dei tiri affrontati':['faced_xg','faced_npxg','eligible','faced_ps','ps_goals','prevented','prevent_rate','ps_quality'],
        'Prese e uscite':['claims','punches','sweeps','pickups'],
        'Distribuzione dal fondo':FAMILIES['Riprese di gioco'],
    }
    for k in ['Passaggi','Progressione','Valore delle azioni','Difesa e duelli','Creazione','Dribbling e conduzioni','Finalizzazione','Qualità del tiro','Finalizzazione su piazzato','Catene e contropiede','Costruzione, piazzati e transizioni']:
        groups[k]=FAMILIES[k]
    return groups


def pct_color(pct):
    if pd.isna(pct):return '#C8D2DA'
    return ('#147CA4' if pct>=90 else '#278DB8' if pct>=75 else '#57A9C9' if pct>=50 else '#83C2D8' if pct>=25 else '#B6D7E3')


def profile(p,pct,selected,n,scope,minimum,unit,other=None,groups=None,touches=None):
    from indicatori import DESCRIPTION
    r=p.loc[selected]
    keeper=r.role=='Portieri'
    txt=f'{r.team} · {r.role} · {int(r.minutes)} minuti · {int(r.games)} {"gara" if r.games==1 else "gare"}'
    out=title(r['name'],txt,'Scheda portiere' if keeper else 'Scheda giocatore')
    head=['save_pct','faced_xg','faced_npxg','faced_ps','prevented','accuracy'] if keeper else ['xg','xg_npxg','psxg','vaep','buildup','xt_positive']
    out+=kpis([(LABELS[k],fmt(r[k]),'P'+fmt(pct.at[selected,k],0) if pd.notna(pct.at[selected,k]) else '—') for k in head])
    note=f'{unit} · {scope} · {n} giocatori con almeno {minimum} minuti'
    if other is not None:note+=f' · Linea scura per {p.at[other,"name"]}'
    out+='<div class="note">'+e(note)+'</div>'
    if touches:
        if len(touches)==1:
            out='<div class="profile-top"><div>'+out+'</div><div>'+touches[0]+'</div></div>'
        else:
            out+=grid(*touches)
    cards=[]
    families=profile_groups(keeper)
    for group in sorted(families,key=lambda name:name!='Costruzione, piazzati e transizioni'):
        keys=families[group]
        if groups and group not in groups:continue
        rows=''
        for k in keys:
            v=pct.at[selected,k]
            score='P'+fmt(v,0) if pd.notna(v) else '—'
            comp=pct.at[other,k] if other is not None else None
            hint=DESCRIPTION[k]
            if other is not None:hint+=f' · {p.at[other,"name"]} {fmt(p.at[other,k])} · P{fmt(comp,0)}'
            marker=f'<em style="left:{comp:.2f}%"></em>' if pd.notna(comp) else ''
            track=f'<div class="bar-track"><div class="bar-fill" style="width:{0 if pd.isna(v) else v:.2f}%;background:{pct_color(v)}"></div>{marker}</div>'
            rows+=f'<div class="metric-row" title="{e(hint)}"><div>{e(LABELS[k])}</div><div class="metric-value">{fmt(r[k])}</div>{track}<div class="metric-pct">{score}</div></div>'
        cards.append(panel(group,'Valore e percentile',rows))
    return out+'<div class="profile-families">'+''.join(cards)+'</div>'


def six_panel(sides, average=False):
    from analytics import team_six, SIX, players
    data = [team_six(l,average) for _,l in sides]
    def value(d,k):
        v = fmt(d[k])
        if k in ('break_pct','first_pct') and pd.notna(d[k]):
            v += '%'
        if k in RATES:
            a,b,_ = RATES[k]
            if d[b]:
                v += f' <small>({fmt(d[a],2 if k=="corner100" else 0)} / {int(d[b])})</small>'
        return v
    rows = [[e(CLUB_LABELS[k]),*[value(d,k) for d in data]] for k in SIX]
    note = ('<details><summary>Come leggere i valori</summary><small>'
            'Buildup somma i crediti individuali, esclusi rifinitore e tiratore. xT Received somma il valore positivo ricevuto su azione. '
            'Tra parentesi trovi xG e corner battuti, primi contatti offensivi e contatti identificati in area entro 8 s, '
            'contropiedi con almeno due partecipanti e contropiedi totali (tiro o xT positivo entro 12 s da riconquista). '
            'Second Ball xG include i tiri entro 10 s da una seconda palla recuperata entro 5 s da una respinta o un duello aereo vinto. '
            'Il trattino indica un denominatore assente.</small></details>')
    for name,l in sides:
        individuals=players(l,False)
        detail=[[e(r['name']),*[fmt(r[k]) for k in SIX]] for _,r in individuals.iterrows()]
        note += ('<details><summary>'+e(name)+' · totali individuali</summary>'
                 +table(['Giocatore','xG Buildup','xT Received','xG / 100 corner','First Contact %','Partecipazione ai contropiedi %','Second Ball xG'],detail)
                 +'<small>La quota individuale usa i contropiedi della squadra nelle gare disputate dal giocatore.</small></details>')
    return panel('Costruzione, piazzati e transizioni','Medie per gara e rapporti sul periodo' if average else 'Totali e rapporti',
                 table(['Indicatore',*[e(name) for name,_ in sides]],rows)+note)


def tactical(values,ref,caption,own='Squadra'):
    panels = []
    for name,(_,keys) in zip(GROUPS,META['groups']):
        rows = []
        for k in keys:
            if k=='xg_npxg':
                v,w=values['xg'],ref['xg']
                rows.append(['xG',fmt(v),fmt(w),delta(v-w)])
            v,w = values[k],ref[k]
            rows.append([e(TEAM_LABELS[k]),fmt(v),fmt(w),delta(v-w) if pd.notna(v+w) else '—'])
        panels.append(panel(name,'',table(['Indicatore',e(own),e(caption),'Δ'],rows,points=(1,))))
    return grid(*panels)


def squad(t,team,p,shots,short=False,average=False):
    t=with_npxga(t)
    g = t[t.team.eq(team)]
    a = standings(t).set_index('team').loc[team]
    own = with_fixtures(shots[shots.team_id.eq(g.team_id.iat[0])&shots.match_id.isin(g.match_id)],t)
    basis='Medie per gara' if average else 'Totali'
    def val(x,count=False):
        return fmt(x/a.games) if average else fmt(x,0 if count else 2)
    span=f'{date(g.date.min(),True)} – {date(g.date.max(),True)}'
    out = title(team,f'{int(a.games)} gare · {int(a.w)} vinte · {int(a.d)} pari · {int(a.l)} perse',f'{int(a["rank"])}° nel periodo · {int(a.points)} punti')
    out+=f'<div class="scope-label">{basis} · {span}</div>'
    out+=kpis([('Gol',val(a.gf,True),f'{val(a.ga,True)} subiti'),('xG',val(a.xg),f'{val(a.xga)} concessi'),
               ('npxG',val(a.xg_npxg),f'{val(a.npxga)} concessi'),
               ('Punti attesi',val(a.xp),f'{val(a.points,True)} ottenuti'),('xT positivo',val(a.xt_positive),f'{val(a.xt_net)} netto'),
               ('VAEP',val(a.vaep),f'{val(g.vaep_diff.sum())} sugli avversari')])
    ticks=[date(x) for x in g.date]
    out+=grid(panel('Occasioni create','Per partita',trend(g,['xg','xg_npxg'],['xG','npxG'],ticks)),
              panel('Occasioni concesse','Per partita',trend(g,['xga','npxga'],['xGA','npxGA'],ticks)))
    opp=with_fixtures(shots[~shots.team_id.eq(g.team_id.iat[0])&shots.match_id.isin(g.match_id)],t)
    out+=grid(panel('Tiri della squadra',shot_summary(own),pitch(own)),panel('Tiri avversari',shot_summary(opp),pitch(opp)))
    lineup = [[e(r['name']),int(r.minutes),int(r.goals),fmt(r.xg),fmt(r.xg_npxg),fmt(r.psxg),fmt(r.buildup),fmt(r.xt_positive),fmt(r.vaep)] for _,r in p.sort_values('vaep',ascending=False).iterrows()]
    out+=panel('Rosa','Totali con il club',table(['Giocatore','Min','Gol','xG','npxG','PSxG','Buildup','xT+','VAEP'],lineup,points=(8,)))
    rows = [[date(r.date),e(r.opp),'C' if r.home else 'T',f'{r.gf}–{r.ga}',fmt(r.xg),fmt(r.xg_npxg),fmt(r.xga),fmt(r.npxga),delta(r.xgd),fmt(r.vaep),fmt(r.bdp)] for r in g.iloc[::-1].itertuples()]
    out+=panel('Gare disputate','Risultati dalla prospettiva del club',table(['Data','Avversaria','Campo','Ris.','xG','npxG','xGA','npxGA','Δ xG','VAEP','BDP %'],rows,(0,1)))
    if short:return out
    out+=panel('Le 58 metriche del report','Medie per gara · confronto con la lega','')
    return out+tactical(g.mean(numeric_only=True),t.mean(numeric_only=True),'Lega')


def match(t,shots,p):
    h,a = t.sort_values('home',ascending=False).iloc
    out = f'<div class="match"><div class="name">{e(h.team)}</div><div class="score">{h.gf} – {a.gf}</div><div class="name">{e(a.team)}</div></div>'
    def series(row):
        return shots[shots.team_id.eq(row.team_id)].sort_values(['period_id','minute','second'])
    out+=grid(*(panel(r.team,f'xG {fmt(r.xg)} · npxG {fmt(r.xg_npxg)} · PSxG {fmt(r.psxg)}',pitch(series(r))) for r in (h,a)))
    steps = pd.DataFrame({'minute':[0],0:[0.],1:[0.],2:[0.],3:[0.]})
    for i,row in enumerate([h,a]):
        s = series(row)
        part = pd.DataFrame({'minute':s.minute,i:s.xg,i+2:s.xg.where(s.context.ne('penalty'),0),1-i:0.,'period_id':s.period_id,'second':s.second})
        steps = pd.concat([steps,part],ignore_index=True)
    steps = steps.fillna(0).sort_values(['period_id','minute','second'])
    out+=grid(panel('Evoluzione xG','Per conclusione in ordine di gioco',trend(steps,[0,1],[h.team,a.team],[f'{int(x)}′' for x in steps.minute],True,True)),
              panel('Evoluzione npxG','Rigori esclusi',trend(steps,[2,3],[h.team,a.team],[f'{int(x)}′' for x in steps.minute],True,True)))
    out+=panel('Confronto','',table(['Metrica',e(h.team),e(a.team)],[[TEAM_LABELS[k],fmt(h[k]),fmt(a[k])] for k in ['shots','sot','xg','xg_npxg','psxg','xt_positive','vaep','ppda','bdp']]))
    out+=panel('Giocatori','Totali della partita',table(['Giocatore','Club','Min','xG','npxG','PSxG','Buildup','xT+','VAEP'],
        [[e(r.player_name),e(r.team),int(r.minutes_played),fmt(r.xg),fmt(r.xg_npxg),fmt(r.psxg),fmt(r.buildup),fmt(r.xt_positive),fmt(r.vaep)] for r in p.sort_values('vaep',ascending=False).itertuples()],(0,1),points=(8,)))
    return out+panel('Le 58 metriche del report',f'{h.team} contro {a.team}','')+tactical(h,a,'Ospiti')
