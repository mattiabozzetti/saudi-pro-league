"""Statistiche dello storico disponibili anche senza l'ambiente di inferenza."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT/'data'
META = json.loads((DATA/'metriche.json').read_text())
GROUPS = ['Possesso e progressione','Minaccia e creazione','Difesa e pressione','Transizioni e piazzati']
from catene import CHAINS
from indicatori import LABELS, FAMILIES, RATES, SUMS, GK, INPUTS, SIX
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


# La sintesi è condivisa da Campionato e dal report della singola squadra.
SUMMARY = {
    'points':'Punti', 'xp':'Punti attesi', 'xg':'xG', 'xg_npxg':'npxG',
    'xga':'xG concessi', 'npxga':'npxG concessi', 'xgd':'Differenza xG',
    'psxg':'PSxG', 'shots':'Tiri', 'prog_ok':'Progressivi riusciti',
    'entries':'Ingressi su passaggio', 'field_tilt':'Field tilt %', 'ppda':'PPDA',
    'bdp':'BDP %', 'high_recoveries':'Recuperi alti', 'xt_positive':'xT positivo',
    'vaep':'VAEP', 'build_seq':'Costruzioni da 5+ passaggi',
}
CLUB_LABELS = {
    **LABELS, **TEAM_LABELS, **SUMMARY, 'goals':'Gol senza autogol',
    'gd':'Differenza reti', 'npxgd':'Differenza npxG', 'conceded':'Gol subiti dai portieri',
    'big_chances':'Grandi occasioni su azione e contropiede', 'big_shots':'Grandi occasioni totali',
    'linked_shots':'Passaggi chiave su tiro', 'gf':'Gol segnati', 'opp_vaep':'VAEP avversario', 'vaep_diff':'Differenza VAEP',
    'build_exit':'Costruzioni arrivate al terzo finale', 'build_shot':'Costruzioni con tiro',
    'xg_op':'xG su azione e contropiede', 'xg_open_play':'xG su azione senza contropiedi',
    'style_progress':'Progressivi V9 %', 'style_long':'Lanci lunghi V9 %',
    'losses':'Perdite di possesso', 'regain8':'Riconquiste entro 8 s',
    'second_ball_wins':'Seconde palle vinte',
    'break_pct':'Contropiedi con almeno due giocatori %',
    'saves':'Parate', 'xt9_positive':'xT positivo V9',
}


def team_inputs(l):
    # Il denominatore delle transizioni si ripete per ciascun giocatore della gara.
    g = l.groupby(['match_id','team_id'])
    sums = g[['buildup','recv_xt','corners','second_xg','contact_known','contact_won','corner_created']].sum()
    return sums.join(g[['breaks_team','breaks_shared']].max().rename(columns={'breaks_shared':'breaks_in'}))


def team_six(l, average=False):
    games = team_inputs(l)
    data = games.sum()
    for k in SIX:
        if k in RATES:
            a,b,n = RATES[k]
            data[k] = data[a]*n/data[b] if data[b] else np.nan
        elif average and len(games):
            data[k] /= len(games)
    return data


def club_metrics(t, l):
    """Medie delle singole gare. Per i rapporti conta solo una gara con denominatore valido."""
    games = with_npxga(t)
    l = keeper_values(l)
    keys = ['match_id','team_id']
    games = games.assign(gd=games.gf-games.ga, npxgd=games.xg_npxg-games.npxga)
    # Il tipo evento 10 di squadra include anche i blocchi. Le parate dei portieri
    # usano lo stesso campione dei tiri in porta affrontati, inclusi i cambi.
    keeper_keys = [k for k in GK if k in SUMS]
    keeper = l[l.role.eq('Portieri')].groupby(keys)[keeper_keys].sum(min_count=1)
    games = games.drop(columns=keeper_keys, errors='ignore').join(keeper, on=keys, validate='1:1')
    missing = [k for k in SUMS if k not in games and k in l and k not in CHAINS]
    if missing:
        detail = l.groupby(keys)[missing].sum(min_count=1)
        games = games.join(detail, on=keys, validate='1:1')
    inputs = team_inputs(l)
    games = games.drop(columns=inputs.columns,errors='ignore').join(inputs,on=keys,validate='1:1')
    rates = {k:factor*games[a]/games[b].where(games[b]>0)
             for k,(a,b,factor) in RATES.items() if a in games and b in games}
    games = games.assign(**rates)
    groups = {
        'Sintesi':list(SUMMARY),
        'Risultati e costruzione':'points xp gf ga gd xg xg_npxg xga npxga xgd npxgd psxg psxga vaep opp_vaep vaep_diff build_seq build_exit build_shot'.split(),
        **{name:list(keys) for name,(_,keys) in zip(GROUPS,META['groups'])},
        **{name:list(keys) for name,keys in FAMILIES.items()},
    }
    groups['Possesso e progressione'] += ['losses']
    groups['Difesa e pressione'] += ['ppda','bdp','regain8','second_ball_wins']
    groups['Valore delle azioni'] += ['xt9_positive']
    # Alcune metriche dei singoli e della V9 descrivono lo stesso indicatore di squadra.
    aliases = {'accuracy':'execution_pass_accuracy', 'dribble_rate':'dribble_success_pct',
               'aerial':'aerials', 'aerial_rate':'aerial_win_pct', 'xt100':'xt_per100',
               'xg_fast':'xg_fastbreak', 'xg_set':'xg_setpiece', 'keypasses':'linked_shots',
               'clearance':'clearances', 'long_share':'style_long'}
    groups = {name:list(dict.fromkeys(aliases.get(k,k) for k in cols if k in games))
              for name,cols in groups.items()}
    keys = list(dict.fromkeys(k for cols in groups.values() for k in cols))
    return games.groupby('team')[keys].mean(), groups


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
    m = g[SUMS+INPUTS].sum().copy()
    m['minutes'] = g.minutes_played.sum()
    m['games'] = g.size()
    m['starts'] = g.is_starter.sum()
    m['name'] = g.player_name.last()
    m['team'] = g.team.agg(lambda x:' / '.join(x.unique()))
    roles = l[l.role.ne('N.d.')].groupby(['player_id','role']).minutes_played.sum().reset_index()
    roles = roles.sort_values('minutes_played').drop_duplicates('player_id',keep='last')
    m['role'] = roles.set_index('player_id').role.reindex(m.index).fillna('N.d.')
    rates={k:n*m[a]/m[b].where(m[b]>0) for k,(a,b,n) in RATES.items()}
    m=m.drop(columns=INPUTS)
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
