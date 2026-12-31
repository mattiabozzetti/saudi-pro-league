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
                        shooters=set(), shots=[], touches=0, actions=[], people={r.player_id})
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


def side_fields(a,kind):
    from campo import surface, arrows, density, draw_heat, xy, label, BLUE
    from collections import Counter
    groups=split_balls(a,kind)
    direct=kind=='Punizione diretta'
    layers=[density(g,dest=True) for _,g in groups] if not direct else []
    heat_peak=max((layer[1].max() for layer in layers if layer is not None),default=1)
    counts=[Counter(p['physical'] for p in g.piece) for _,g in groups]
    peak=max([1]+[z[k] for z in counts for k in ZONES])
    out=''
    if kind!='Corner':
        out='<small>Zona di battuta · tre fasce di uguale larghezza, guardando verso la porta avversaria.</small>'
    titles=['Punto di tiro · punizioni dirette'] if direct else ['Primo arrivo','Traiettorie · passa sulle frecce per i dettagli','Densità degli arrivi']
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
                chart=distribution(g.piece.tolist(),peak,side)
            elif mode==1:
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
        details.append([f'{e(r.fixture)} · {r.minute}′{int(r.second):02}',p['zone'],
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
        for name in [*ZONES,'Fuori area','N.d.']:
            subset = [p for p in plays if p['zone']==name]
            if not subset and name=='N.d.':
                continue
            shots = [s for p in subset for s in p['shots']]
            zones.append([name,len(subset),fmt(100*len(subset)/len(plays),1)+'%',len(shots),fmt(sum(s[2] for s in shots))])
        summary = table(['Destinazione','N','Quota','Tiri','xG'],zones)
        if split:
            caption='Entrambi i lati' if split=='Corner' else 'Tutte le fasce'
            body = (side_fields(a,split)+'<div class="corner-pair"><div><b>'+caption+'</b>'+summary+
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
        body += ('Primo arrivo anche su battuta fallita, campi orientati verso destra. Nel riepilogo primo e secondo palo sono relativi al lato di battuta. Centro entro 2 m dall’asse. Area piccola fino a 5,5 m dalla linea di porta, dietro da 5,5 a 16,5 m. Pali fino a 10 m dall’asse. Entro 30 s nello stesso possesso. Prima del primo tiro si contano gli eventi intermedi registrati, '
                 'esclusa la battuta. I singoli tocchi fisici non sono osservabili. xA stimati = xG del tiro dopo un passaggio riuscito di un compagno entro 10 s e 12 m dal punto di arrivo.')
    body += '</small></details><details><summary>Dettaglio delle battute</summary>'
    return hint,body+table(['Partita','Zona','Sequenza fino al tiro e conclusioni','Azioni','xG','xA'],details,left=(0,1,2))+'</details>'
