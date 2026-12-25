"""Statistiche dello storico disponibili anche senza l'ambiente di inferenza."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT/'data'
META = json.loads((DATA/'metriche.json').read_text())
GROUPS = ['Possesso e progressione','Minaccia e creazione','Difesa e pressione','Transizioni e piazzati']
from indicatori import LABELS, FAMILIES, RATES, SUMS, GK
ALL = 'Tutta la lega'
ROLE = 'Pari ruolo'
TEAM_LABELS = dict(zip(META['labels'],[
    'Quota passaggi %','Lanci lunghi %','Progressivi %','Destinazione ultimo terzo %','Cambi di gioco %',
    'Precisione passaggi %','Field tilt %','Sequenze aperte','xT+ / 100 sequenze','xG / 100 sequenze',
    'xT positivo','xT netto','xT perso su errori','xT perso su passaggi riusciti','xT+ / 100 passaggi','xT+ ultimo terzo',
    'xT+ zona centrale avanzata','npxG','xG su azione','xG in contropiede','Grandi occasioni',
    'Tiri da passaggio','xG da cross','xG da scarico','xG da filtrante','xG da centro','xG da cambio gioco','xG senza passaggio',
    'PPDA','Altezza azioni difensive','Recuperi alti','Recuperi alti / 100 passaggi avv.','Duelli aerei','Duelli aerei vinti %',
    'Dribbling','Dribbling riusciti %','Contrasti','Contrasti con possesso %','Rinvii difensivi','Riconquiste in 8 s %',
    'Seconde palle vinte %','Costruzione lunga avv. %','Errori in costruzione avv. %','Recuperi','Cambi di possesso a favore',
    'xT+ in 15 s da recupero','xG in 15 s da recupero','xT+ in 15 s da riconquista','xG in 15 s da riconquista',
    'Riprese di gioco','xG in 30 s da ripresa','xG / 100 riprese','xG da piazzato','xG da corner','xG da punizione indiretta',
    'xG da punizione diretta','xG da rimessa laterale','xG da rigore'],strict=True))
TEAM_LABELS.update(xg='xG',xga='xG concessi',xgd='Differenza xG',psxg='PSxG',psxga='PSxG concessi',vaep='VAEP',
                   off='VAEP offensivo',**{'def':'VAEP difensivo'},bdp='BDP %',xa='xA su tiro',shots='Tiri',sot='Tiri in porta',
                   xt9='xT netto V9',gf='Gol',ga='Gol subiti')


def seasons():
    return sorted([p.parent.name for p in DATA.glob('*/info.json')],reverse=True)


def keeper_values(l):
    if 'faced_npxg' in l:return l
    # I Parquet storici usano la probabilità costante del modello Zekri per ogni rigore.
    penalty_reference=0.7714285714285715
    return l.assign(faced_npxg=(l.faced_xg-l.penalties_faced*penalty_reference).clip(lower=0))


def with_npxga(t):
    if 'npxga' in t:return t
    against=t.groupby('match_id').xg_npxg.transform('sum')-t.xg_npxg
    return t.assign(npxga=against)


def standings(t):
    x = with_npxga(t).assign(games=1,w=t.points.eq(3),d=t.points.eq(1),l=t.points.eq(0))
    cols = ['games','points','xp','w','d','l','gf','ga','xg','xg_npxg','xga','npxga','xgd','psxg','vaep','xt_positive','xt_net','shots']
    a = x.groupby('team')[cols].sum().reset_index()
    a['gd'] = a.gf-a.ga
    a = a.sort_values(['points','gd','gf','team'],ascending=[False,False,False,True]).reset_index(drop=True)
    a['rank'] = a.index+1
    return a


def players(l,per90=True):
    # Una sola osservazione per ID anche dopo trasferimenti o cambi di nome.
    l=keeper_values(l)
    g = l.groupby('player_id',sort=False)
    m = g[SUMS].sum().copy()
    m['minutes'] = g.minutes_played.sum()
    m['games'] = g.size()
    m['starts'] = g.is_starter.sum()
    m['name'] = g.player_name.last()
    m['team'] = g.team.agg(lambda x:' / '.join(x.unique()))
    roles = l[l.role.ne('N.d.')].groupby(['player_id','role']).minutes_played.sum().reset_index()
    roles = roles.sort_values('minutes_played').drop_duplicates('player_id',keep='last')
    m['role'] = roles.set_index('player_id').role.reindex(m.index).fillna('N.d.')
    rates={k:n*m[a]/m[b].where(m[b]>0) for k,(a,b,n) in RATES.items()}
    if per90:
        m = pd.concat([m[SUMS].mul(90/m.minutes,axis=0),m.drop(columns=SUMS)],axis=1)
    m=pd.concat([m,pd.DataFrame(rates,index=m.index)],axis=1)
    m.loc[m.role.ne('Portieri'),GK]=np.nan
    return m.sort_values('minutes',ascending=False)


def percentiles(p,minimum,scope,keys=None):
    """Distribuzione empirica MATAnalysis. Nessun arrotondamento prima del rango."""
    keys=list(keys or LABELS)
    ok = p.minutes.ge(minimum)
    out = pd.DataFrame(np.nan,index=p.index,columns=keys)
    counts = pd.Series(0,index=p.index)
    groups = p.groupby('role') if scope==ROLE else [(ALL,p)]
    for role,rows in groups:
        if role=='N.d.':
            continue
        ref=ok.loc[rows.index].to_numpy()
        counts.loc[rows.index]=ref.sum()
        values=rows[keys].to_numpy(dtype=float)
        results=np.full_like(values,np.nan)
        for j,k in enumerate(keys):
            if k in GK and role not in ('Portieri',ALL):
                continue
            x=values[:,j]
            vals=np.sort(x[ref & np.isfinite(x)])
            if len(vals)<3 or vals[0]==vals[-1]: continue
            results[:,j]=100*np.searchsorted(vals,x,side='right')/len(vals)
            results[~np.isfinite(x),j]=np.nan
        out.loc[rows.index]=results
    return out,counts


def coverage(t,l):
    total = t.valued.sum()
    return l.valued.sum()/total if total else 0
