"""Riprese nel blocco di controllo definito in estendi.sequences."""
from math import hypot, isfinite
from collections import defaultdict
import pandas as pd
from report import e, fmt, table

ZONES = ['Prima del palo','Primo palo','Centro · area piccola','Centro · dietro','Secondo palo','Oltre il secondo']
DIRECT = {'direct_fk':'Punizione diretta','penalty':'Rigore'}
STOP = {2,4,5,6,27,30,58}


def zone(y, x2, y2):
    if not (0 <= y <= 100 and 0 <= x2 <= 100 and 0 <= y2 <= 100):
        return 'N.d.'
    if x2 < 100-16.5/1.05 or abs(y2-50)*.68 > 20.16:
        return 'Fuori area'
    lateral = (y2-50)*.68*(1 if y >= 50 else -1)
    if abs(lateral) <= 2:
        return 'Centro · area piccola' if x2 >= 100-5.5/1.05 else 'Centro · dietro'
    if lateral > 2:
        return 'Prima del palo' if lateral > 10 else 'Primo palo'
    return 'Oltre il secondo' if lateral < -10 else 'Secondo palo'


def annotate(d):
    # Prima dei filtri per squadra, giocatore e minuto, conservando l'ordine del feed.
    fields = 'match_id period_id team_id minute second type_id player_id player_name dead shot own context xg outcome x y end_x end_y'.split()
    a = d.loc[d.type_id.isin(STOP | {1,3,7,8,10,11,12,13,14,15,16,49,50,61}), fields]
    plays = {}
    play = None
    for r in a.itertuples():
        t = r.minute*60+r.second
        key = (r.match_id,r.period_id,r.team_id)
        direct = r.shot and not r.own and r.context in DIRECT
        if r.dead or direct:
            play = dict(kind=r.dead or DIRECT[r.context], zone='Tiro diretto' if direct else zone(r.y,r.end_x,r.end_y),
                        goal=False, shooters=set(), shots=[], touches=0, actions=[], people={r.player_id})
            play['physical'] = zone(100,r.end_x,r.end_y) if not direct else 'Tiro diretto'
            plays[r.Index] = play
            owner, start, previous, last = key, t, t, None
        if play is None:
            continue
        if key != owner or not 0 <= t-start <= 30 or not 0 <= t-previous <= 20 or r.type_id in STOP:
            play = None
            continue
        previous = t
        if r.shot:
            if not r.own:
                creator = None
                if (last and last.outcome == 1 and last.player_id != r.player_id and t-last.minute*60-last.second <= 10
                        and hypot((last.end_x-r.x)*1.05,(last.end_y-r.y)*.68) <= 12):
                    creator = last.player_name
                    play['people'].add(last.player_id)
                play['goal'] |= r.type_id==16
                play['shooters'].add(r.player_id)
                play['shots'].append((r.player_name,creator,r.xg if isfinite(r.xg) else 0,t-start))
                play['people'].add(r.player_id)
            last = None
            if direct or r.type_id == 16:
                play = None
            continue
        if not r.dead and not play['shots']:
            play['touches'] += 1
            play['actions'].append(r.player_name)
        last = r if r.type_id == 1 else None
    d['piece'] = pd.Series(plays,dtype=object).reindex(d.index)
    return d


def distribution(plays, peak=None, side=''):
    """Posizioni reali sul campo. I nomi dei pali dipendono dal lato di battuta."""
    from campo import surface, label, BLUE, NAVY
    from collections import Counter
    counts = Counter(p.get('physical',p['zone']) for p in plays)
    peak = peak or max([1]+[counts[k] for k in ZONES])
    names = list(ZONES)
    if side=='Destra':
        names = [ZONES[i] for i in [5,4,2,3,1,0]]
    elif side!='Sinistra':
        names = ['Esterno sinistro','Palo sinistro',*ZONES[2:4],'Palo destro','Esterno destro']
    boxes = [(459.5,85,82.5,51),(459.5,136,82.5,40),(514.5,176,27.5,20),
             (459.5,176,55,20),(459.5,196,82.5,40),(459.5,236,82.5,51)]
    bg,fg = '', ''
    fg += '<rect x="34" y="46" width="216" height="280" rx="8" fill="white" opacity=".92"/>'
    for i,(name,key) in enumerate(zip(names,ZONES+['Fuori area','N.d.'])):
        n=counts[key]
        y=76+32*i
        fg+=label(48,y,name,NAVY,15,'start')+label(235,y,str(n),BLUE,17,'end')
        if i>=6:
            continue
        x,y,w,h=boxes[i]
        bg+=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{BLUE}" opacity="{.06+.6*n/peak:.3f}" stroke="white"/>'
        fg+=f'<g><title>{name} · {n}</title>'+label(x+w/2,y+h/2+5,str(n),'white' if n/peak>.7 else NAVY,15)+'</g>'
    return surface(fg,bg)


def split_balls(a,kind):
    if kind=='Corner':
        return [('Sinistra',a[a.y.ge(50)]),('Destra',a[a.y.lt(50)])]
    return [('Sinistra',a[a.y.gt(200/3)]),('Centro',a[a.y.between(100/3,200/3)]),
            ('Destra',a[a.y.lt(100/3)])]


# Metri dalla linea laterale sinistra e dalla linea di fondo, porta in alto.
BOX = (13.84,24.84,30.95,37.05,43.16,54.16)
CELLS = [(0,13.84,0,16.5),(13.84,24.84,0,16.5),
         (43.16,54.16,0,16.5),(54.16,68,0,16.5)]
CELLS += [(x,y,d,h) for d,h in ((0,5.5),(5.5,16.5)) for x,y in zip(BOX[1:4],BOX[2:5])]
CELLS += [(i*68/3,(i+1)*68/3,16.5,52.5) for i in range(3)]


def arrival_cell(x,y):
    if not (50<=x<=100 and 0<=y<=100):
        return None
    lateral,depth = (100-y)*.68,(100-x)*1.05
    # Includi i punti sulla linea dell'area nel conteggio interno.
    if depth<=16.5 and BOX[0]<=lateral<=BOX[-1]:
        if lateral<BOX[1]:return 1
        if lateral>BOX[-2]:return 2
        return (4 if depth<=5.5 else 7)+int(lateral>=BOX[2])+int(lateral>=BOX[3])
    if depth<=16.5:return 0 if lateral<34 else 3
    return 10+min(2,int(lateral*3/68))


CELL_NAMES = ['Fascia SX','Area laterale SX','Area laterale DX','Fascia DX',
              'Area piccola SX','Area piccola centro','Area piccola DX',
              'Dietro area piccola SX','Dietro area piccola centro','Dietro area piccola DX',
              'Fuori area SX','Fuori area centro','Fuori area DX','Metà difensiva','Coordinate assenti']
CELL_ORDER = [0,1,4,5,6,7,8,9,2,3,10,11,12,13,14]


def destination(r):
    cell = arrival_cell(r.end_x,r.end_y)
    if cell is not None:
        return cell
    return 13 if 0<=r.end_x<50 and 0<=r.end_y<=100 else 14


def production(plays):
    shots = [s for p in plays for s in p['shots']]
    second = [p['shots'][0] for p in plays if p['shots'] and p['touches']==1]
    return (len(plays),len(shots),sum(p['goal'] for p in plays),
            sum(s[2] for s in shots),sum(s[2] for s in shots if s[1]),
            sum(p['touches']>0 for p in plays),
            sum(bool(p['shots']) and not p['touches'] for p in plays),
            len(second),sum(s[2] for s in second),sum(s[2] for s in second if s[1]),
            sum(bool(p['shots']) and p['touches']>=2 for p in plays))


def zone_table(g):
    grouped=defaultdict(list)
    for r in g.itertuples():
        grouped[destination(r)].append(r.piece)
    totals=production(g.piece.tolist())
    def share(value,base):
        return fmt(100*value/base,1)+'%' if base else '—'
    def row(name,values):
        n,shots,goals,xg,xa,touched,first,second,g2,a2,later=values
        return [name,n,share(n,totals[0]),shots,goals,fmt(xg),share(xg,totals[3]),
                fmt(xa),share(xa,totals[4]),touched,first,second,fmt(g2),fmt(a2),later]
    rows=[row(CELL_NAMES[i],production(grouped[i])) for i in CELL_ORDER if i<13 or i in grouped]
    rows.append(row('Totale',totals))
    return '<div class="zone-detail">'+table(
        ['Primo arrivo','N','Quota','Tiri','Gol','xG','% xG','xA','% xA','2° tocco',
         'Tiro immed.','Tiro al 2°','xG al 2°','xA al 2°','Tiro al 3°+'],rows)+'</div>'


def zone_report(a,kind):
    out=('<div class="zone-report"><b>Produzione per zona di arrivo</b>'
         '<small>SX e DX come sulla mappa. Le quote sono calcolate sul totale della singola tabella. '
         'Il 2° tocco indica un’azione intermedia registrata, anche senza tiro. '
         'Per il tiro al 2° e i relativi xG e xA conta solo la prima conclusione dopo una sola azione intermedia. '
         'I totali comprendono anche le ribattute.</small>'+zone_table(a))
    for side,g in split_balls(a,kind):
        if len(g):
            out+=f'<details><summary>{side} · {len(g)} battute per zona</summary>'+zone_table(g)+'</details>'
    return out+'</div>'


def arrival_pitch(counts,peak,side,kind):
    tiles,values='',''
    for i,(l,r,t,b) in enumerate(CELLS):
        n,shots=counts[i]
        x,y=(l+r)*5,(t+b)*5
        opacity=.1+.58*n/peak if n else 0
        tiles+=f'<rect x="{l*10}" y="{t*10}" width="{(r-l)*10}" height="{(b-t)*10}" fill="#299ed1" fill-opacity="{opacity:.3f}" stroke="#94b7c8" stroke-width="1.5"/>'
        ink='#123950' if n else '#8199a7'
        values+=(f'<g fill="{ink}"><title>{CELL_NAMES[i]} · {n} battute · {shots} con tiro</title>'
                 f'<text x="{x}" y="{y-1}" font-size="26" font-weight="700">{n}</text>'
                 f'<text x="{x}" y="{y+20}" font-size="18">{shots}</text></g>')
    flag=0 if side=='Sinistra' else 680
    mark=f'<circle cx="{flag}" cy="0" r="7" fill="#057cae"/>' if kind=='Corner' else ''
    return (f'<svg class="viz corner-half" role="img" aria-label="Arrivi · {kind} · {side}" viewBox="-8 -27 696 561" text-anchor="middle">'
            '<rect x="0" y="0" width="680" height="525" fill="#f3f8fa"/>'+tiles+
            '<path d="M0 0H680V525H0ZM138.4 0V165H541.6V0M248.4 0V55H431.6V0M267 165A91.5 91.5 0 0 0 413 165M248.5 525A91.5 91.5 0 0 1 431.5 525" stroke="#799fb0" stroke-width="3" fill="none"/>'
            '<path d="M303.4 0V-21H376.6V0" fill="none" stroke="#154562" stroke-width="4"/>'
            f'{mark}{values}</svg>')


def restart_overview(groups,kind):
    noun='Corner' if kind=='Corner' else 'Punizioni'
    title='Panoramica dei corner' if kind=='Corner' else 'Panoramica delle punizioni su passaggio'
    packed=[]
    for side,g in groups:
        counts=defaultdict(lambda:[0,0])
        for r in g.itertuples():
            pair=counts[arrival_cell(r.end_x,r.end_y)]
            pair[0]+=1
            pair[1]+=bool(r.piece['shots'])
        packed.append((side,g,counts))
    peak=max([1]+[v[0] for _,_,c in packed for k,v in c.items() if k is not None])
    out=f'<div class="corner-block"><b>{title}</b><div class="corner-pair overview-pair lanes-{len(groups)}">'
    for side,g,c in packed:
        n=len(g)
        inside=sum(c[i][0] for i in range(10) if i not in (0,3))
        shots=sum(len(p['shots']) for p in g.piece)
        with_shot=sum(bool(p['shots']) for p in g.piece)
        goals=sum(p['goal'] for p in g.piece)
        value=sum(s[2] for p in g.piece for s in p['shots'])
        def percent(v):
            return fmt(100*v/n,0)+'%' if n else '—'
        origin='dal centro' if side=='Centro' else 'da '+side.lower()
        out+=f'<div class="corner-summary"><strong>{noun} {origin}</strong><div class="corner-numbers">'
        for key,v,sub in [('Battute',n,''),('In area',inside,percent(inside)),('Tiri',shots,''),('xG',fmt(value),'')]:
            out+=f'<div>{key}<span>{v}</span><small>{sub}</small></div>'
        out+='</div><b>Punti di arrivo delle battute</b>'+arrival_pitch(c,peak,side,kind)
        out+='<div class="arrival-key">In ogni zona · <b>battute</b> sopra, battute con tiro sotto</div>'
        if c[None][0]:
            out+=f'<small>Fuori mappa o senza coordinate · {c[None][0]}</small>'
        for title,v in [('Con tiro',with_shot),('Con gol',goals)]:
            out+=(f'<div class="corner-rate">{title}<span>{v}/{n} · {percent(v)}</span>'
                  f'<div><i style="width:{100*v/max(1,n):.3f}%"></i></div></div>')
        out+='<details><summary>Battitori, riceventi e tipo di battuta</summary>'
        receivers=g.get('receiver_name',pd.Series(index=g.index,dtype=object)).fillna('Non identificato')
        short=(((g.x-g.end_x)*1.05)**2+((g.y-g.end_y)*.68)**2)**.5
        types=short.map(lambda v:'N.d.' if pd.isna(v) else 'Corto' if v<=15 else 'Oltre 15 m')
        for title,items in [('Battitori',g.player_name),('Riceventi stimati',receivers),('Lunghezza',types)]:
            rows=[[e(name),int(num),percent(num)] for name,num in items.value_counts().items() if num]
            out+=table([title,'N','Quota'],rows)
        out+='</details></div>'
    return out+'</div></div>'


def side_fields(a,kind):
    from campo import surface, arrows, density, draw_heat, xy, label, BLUE
    groups=split_balls(a,kind)
    direct=kind=='Punizione diretta'
    layers=[density(g,dest=True) for _,g in groups] if not direct else []
    heat_peak=max((layer[1].max() for layer in layers if layer is not None),default=1)
    out=''
    if kind!='Corner':
        out='<small>Zona di battuta · tre fasce di uguale larghezza, guardando verso la porta avversaria.</small>'
    if not direct:
        out+=restart_overview(groups,kind)+zone_report(a,kind)
    titles=['Punto di tiro · punizioni dirette'] if direct else ['Traiettorie · passa sulle frecce per i dettagli','Densità degli arrivi']
    for mode,title in enumerate(titles):
        out+=f'<div class="corner-block"><b>{title}</b><div class="corner-pair lanes-{len(groups)}">'
        for i,(side,g) in enumerate(groups):
            value=sum(s[2] for p in g.piece for s in p['shots'])
            word='battuta' if len(g)==1 else 'battute'
            if direct:
                dots=''
                for r in g.itertuples():
                    x,y=xy(r.x,r.y)
                    dots+=f'<circle cx="{x}" cy="{y}" r="{5+12*r.xg}" fill="{BLUE}" stroke="white"><title>{e(r.player_name)} · {r.minute}′ · {e(r.fixture)} · {fmt(r.xg,3)} xG</title></circle>'
                chart=surface(dots)
            elif mode==0:
                chart=arrows(g,complete=True) if len(g) else surface(label(280,192,'Nessuna battuta'))
            else:
                chart=draw_heat(layers[i],heat_peak) if layers[i] is not None else surface(label(280,192,'Nessun arrivo'))
            out+=f'<div><strong>{side} · {len(g)} {word} · {fmt(value)} xG</strong>'+chart+'</div>'
        out+='</div></div>'
    return out


def analysis(a, direct=False, maps=None, split=None):
    plays = a.piece.tolist()
    stats = defaultdict(lambda:[0,0,0.,0.,0.])
    details = []
    bins = [0]*4
    for r in a.itertuples():
        p = r.piece
        shots = p['shots']
        n = p['touches']
        bins[min(n,2) if shots else 3] += 1
        xg = sum(s[2] for s in shots)
        xa = sum(s[2] for s in shots if s[1])
        stats[r.player_name][0] += 1
        stats[r.player_name][4] += xg
        sequence = [e(r.player_name), *map(e,p['actions'])]
        for shooter, creator, value, seconds in shots:
            stats[shooter][1] += 1
            stats[shooter][2] += value
            if creator:
                stats[creator][3] += value
            sequence.append(f'{e(shooter)} (+{int(seconds)}″ · {fmt(value)} xG · xA {e(creator) if creator else "—"})')
        details.append([f'{e(r.fixture)} · {r.minute}′{int(r.second):02}',CELL_NAMES[destination(r)] if split and not direct else p['zone'],
                        ' → '.join(sequence),n if shots else '—',fmt(xg),fmt(xa)])
    if not plays:
        return '0 battute','<small>Nessuna battuta nel periodo.</small>'
    total = sum(v[2] for v in stats.values())
    hint = f'{len(a)} battute · {sum(v[1] for v in stats.values())} tiri · {fmt(total)} xG · {fmt(sum(v[3] for v in stats.values()))} xA'
    rows = [[e(name),b,s,fmt(g),fmt(x),fmt(v)] for name,(b,s,g,x,v) in
            sorted(stats.items(), key=lambda item: (-sum(item[1][2:4]),-item[1][4],-item[1][0]))]
    people = '<div class="piece-list">'+table(['Giocatore','Battute','Tiri','xG','xA','xG da battute'],rows)+'</div>'
    body = side_fields(a,split)+people if direct and split else people
    if not direct:
        bins_table = table(['Tiro immediato','1 azione','2+ azioni','Senza tiro'],[bins])
        zones = []
        for name in ([] if split else [*ZONES,'Fuori area','N.d.']):
            subset = [p for p in plays if p['zone']==name]
            if not subset and name=='N.d.':
                continue
            shots = [s for p in subset for s in p['shots']]
            zones.append([name,len(subset),fmt(100*len(subset)/len(plays),1)+'%',len(shots),fmt(sum(s[2] for s in shots))])
        summary = table(['Destinazione','N','Quota','Tiri','xG'],zones)
        if split:
            caption='Sequenze fino al primo tiro'
            body = (side_fields(a,split)+'<div class="corner-pair"><div><b>'+caption+'</b>'+
                    bins_table+'</div><div><b>Contributi</b>'+people+'</div></div>')
        elif maps:
            paths, density_map, sides = maps
            def section(title,chart,aside):
                return (f'<div class="piece-section"><div><b>{title}</b>{chart}</div>'
                        f'<div>{aside}</div></div>')
            body = section('Primo arrivo',distribution(plays),summary)
            body += section('Traiettorie · passa sulle frecce per i dettagli',paths,people)
            body += section('Densità degli arrivi',density_map,
                            '<b>Sequenza fino al tiro</b>'+bins_table+'<b>Lato della battuta</b>'+sides)
        else:
            body = distribution(plays)+summary+bins_table+people
    body += '<details><summary>Metodo e zone</summary><small>xG da battute = xG generati dal battitore, già inclusi nei tiri. '
    if not direct:
        body += ('La mappa mostra il primo arrivo anche su battuta fallita. La metà difensiva è conteggiata separatamente. '
                 'Entro 30 s nello stesso possesso. Prima del primo tiro si contano gli eventi intermedi registrati, '
                 'esclusa la battuta. I singoli tocchi fisici non sono osservabili. xA stimati = xG del tiro dopo un passaggio riuscito di un compagno entro 10 s e 12 m dal punto di arrivo.')
    body += '</small></details><details><summary>Dettaglio delle battute</summary>'
    return hint,body+table(['Partita','Zona','Sequenza fino al tiro e conclusioni','Azioni','xG','xA'],details,left=(0,1,2))+'</details>'
