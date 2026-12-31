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
                        shots=[], touches=0, actions=[], people={r.player_id})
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


def distribution(plays):
    counts = defaultdict(int)
    for p in plays:
        counts[p['zone']] += 1
    # 12 px/m. La porta e le due aree sono in scala, con la battuta a sinistra.
    peak = max([1]+[counts[k] for k in ZONES])
    bounds = [18,140,236,284,380,502]
    fills, labels = [], []
    for i,(name,short) in enumerate(zip(ZONES,['Prima','1° palo','Piccola','Dietro','2° palo','Oltre'])):
        n = counts[name]
        col = i if i<3 else i-1
        x,end = bounds[col:col+2]
        mid = (x+end)/2
        y,h,ty = {2:(34,66,51),3:(100,132,186)}.get(i,(34,198,119))
        fills.append(f'<rect x="{x}" y="{y}" width="{end-x}" height="{h}" fill="#00759e" fill-opacity="{.06+.56*n/peak:.3f}" stroke="white" stroke-width="1"/>')
        ink = '#fff' if n/peak>.68 else '#153d4e'
        size = 12 if col==2 else 15
        labels.append(f'<g fill="{ink}"><title>{name} · {n}</title><text x="{mid}" y="{ty}" font-size="{size}">{short}</text><text x="{mid}" y="{ty+32}" font-size="27" font-weight="700">{n}</text></g>')
    return ('<svg class="viz" role="img" aria-label="Primo arrivo in area per zona" viewBox="0 0 520 293" text-anchor="middle">'
            '<rect width="520" height="293" rx="8" fill="#f1f7f6"/>'
            '<text x="84" y="23" font-size="14" fill="#176382">← Lato battuta</text>'
            '<path d="M216 34V10H304V34" fill="white" stroke="#296883" stroke-width="3"/>'
            +''.join(fills)+
            '<path d="M0 34H520M18 34V232H502V34M150 34V100H370V34M172 232A110 110 0 0 0 348 232" fill="none" stroke="#648f98" stroke-width="1.6"/>'
            '<circle cx="260" cy="166" r="3" fill="#285568"/>'
            +''.join(labels)+
            f'<text x="80" y="266" fill="#285568" font-size="15">Fuori area · {counts["Fuori area"]}</text>'
            f'<text x="452" y="266" fill="#285568" font-size="15">N.d. · {counts["N.d."]}</text></svg>')


def analysis(a, direct=False, maps=None):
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
    body = people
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
        if maps:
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
        body += ('Primo arrivo anche su battuta fallita, lati specchiati. Centro entro 2 m dall’asse. Area piccola fino a 5,5 m dalla linea di porta, dietro da 5,5 a 16,5 m. Pali fino a 10 m dall’asse. Entro 30 s nello stesso possesso. Prima del primo tiro si contano gli eventi intermedi registrati, '
                 'esclusa la battuta. I singoli tocchi fisici non sono osservabili. xA stimati = xG del tiro dopo un passaggio riuscito di un compagno entro 10 s e 12 m dal punto di arrivo.')
    body += '</small></details><details><summary>Dettaglio delle battute</summary>'
    return hint,body+table(['Partita','Zona','Sequenza fino al tiro e conclusioni','Azioni','xG','xA'],details,left=(0,1,2))+'</details>'
