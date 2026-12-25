"""Inferenza con i pesi locali del 20/12. Nessun fit sui dati in ingresso."""
from pathlib import Path
from functools import lru_cache
import json
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'recupero'
W = RAW / 'modelli/modelli_esportati'
V9 = RAW / 'v9'
KEY = ['match_id','team_id']
ORDER = ['match_id','period_id','minute','second','event_id']
STOP = {2,4,5,6,27,30,58}
SHOTS = {13,14,15,16}
ACTIONS = [1,3,7,8,12,13,14,15,16,49,50,61]
CONTACT = set(ACTIONS)


@lru_cache
def weights(name):
    path = W / name
    return joblib.load(path.with_suffix('.joblib')), json.loads(path.with_suffix('.json').read_text())


def predict(name, frame):
    model, spec = weights(name)
    return model.predict_proba(frame[spec['feature_order']])[:,1]


def contexts(d):
    result = {}
    last_team = prev = restart = recovery = None
    cols = ['match_id','period_id','team_id','t','type_id','outcome','restart_tag','penalty','direct']
    for i, mid, period, team, t, kind, ok, tag, pen, direct in d[cols].itertuples(name=None):
        if (mid,period) != prev or kind in STOP:
            restart = recovery = last_team = None
        if tag:
            restart = team,tag,t
        if kind in (49,8,7) and ok:
            recovery = team,t
        if kind in SHOTS:
            ctx = 'open_play'
            if pen:
                ctx = 'penalty'
            elif direct:
                ctx = 'direct_fk'
            elif restart and restart[0]==team and 0<=t-restart[2]<=30:
                ctx = restart[1]
            elif recovery and recovery[0]==team and 0<=t-recovery[1]<=12:
                ctx = 'fastbreak'
            result[i] = ctx
        if kind in CONTACT:
            if kind not in SHOTS and last_team and last_team!=team and restart and t-restart[2]>15:
                restart = None
            last_team = team
        prev = mid,period
    return pd.Series(result, dtype=object)


def shots(d):
    s = d.loc[d.shot & ~d.own].copy()
    dx,dy = (100-s.x)*1.05, (s.y-50)*.68
    s['distance'] = np.hypot(dx,dy)
    s['angle'] = np.arctan2(7.32*dx,dx**2+dy**2-3.66**2)
    s['logdist'] = np.log1p(s.distance)
    s['dist2'],s['angle2'] = s.logdist**2,s.angle**2
    tags = s.qualifier_json.fillna('{}').map(json.loads)
    s['head'] = tags.map(lambda q:int('15' in q))
    s['head_dist'] = s['head']*s.logdist
    s['head_angle'] = s['head']*s.angle
    name = 'parametri_logistici/xg_zekri/fixed_contextual_nonpenalty__all_reference_seasons'
    _, spec = weights(name)
    for col in spec['feature_order']:
        if col.startswith('ctx_'):
            s[col] = (s.context==col[4:]).astype(int)
    s['xg'] = np.where(s.penalty,spec['penalty_reference_probability'],predict(name,s))
    s['gy'] = pd.to_numeric(tags.str.get('102'),errors='coerce')
    s['gz'] = pd.to_numeric(tags.str.get('103'),errors='coerce')
    p = s[s.sot & ~s.penalty & s.gy.between(0,100) & s.gz.between(0,100)].copy()
    p['ydev'] = (p.gy-50).abs()
    p['ydev2'],p['z2'],p['yz'] = p.ydev**2,p.gz**2,p.ydev*p.gz
    d['xg'] = s.xg
    d['psxg'] = pd.Series(predict('PSxG_refit/psxg_reference',p),index=p.index) if len(p) else np.nan


def threat(d):
    p = d.loc[d.open_pass & d.x.notna() & d.y.notna()]
    def cell(x,y):
        return np.clip((x/100*12).astype(int),0,11)+12*np.clip((y/100*8).astype(int),0,7)
    a = cell(p.x,p.y)
    b = cell(p.end_x.fillna(0),p.end_y.fillna(0))
    grid = pd.read_csv(next((RAW/'sorgenti').glob('*/zekri_value/xt_grid.csv'))).sort_values('cell').fixed.to_numpy()
    legacy = np.load(V9/'source/models/xt_grid.npy').ravel()
    ok = p.outcome.eq(1)
    valid = ~ok | (p.end_x.notna() & p.end_y.notna())
    # La griglia centrata della V9 conserva i delta dei passaggi riusciti,
    # ma non lo zero assoluto necessario a valutare un passaggio fallito.
    d['xt9'] = pd.Series(np.where(ok,legacy[a]-legacy[b],-legacy[a]),index=p.index).where(valid)
    d['xt'] = pd.Series(np.where(ok,grid[b]-grid[a],-grid[a]),index=p.index).where(valid)


def vaep(d):
    goal = d.type_id.eq(16)
    gd = np.where(d.home ^ d.own,1,-1)*goal.astype(int)
    before = gd.groupby(d.match_id).cumsum()-gd
    split = d.type_id.isin(STOP) | goal
    seg = split.groupby([d.match_id,d.period_id]).cumsum()-split.astype(int)
    cols = ['match_id','period_id','type_id','home','x','y','outcome','t','restart','penalty','own','ex','ey']
    a = d.loc[d.type_id.isin(ACTIONS) & ~(d.type_id.eq(3)&d.overrun),cols].copy()
    a['segment'] = seg
    a['goaldiff'] = before.loc[a.index]*np.where(a.home,1,-1)
    a['goal_now'] = a.type_id.eq(16)
    a['own_now'] = a.own
    a['xend'] = a.ex.where(a.type_id.eq(1),a.x)
    a['yend'] = a.ey.where(a.type_id.eq(1),a.y)
    g = a.groupby(['match_id','period_id'],sort=False)
    for k in ACTIONS:
        a[f'kind{k}'] = a.type_id.eq(k)
    for i in [1,2]:
        same = g.home.shift(i).eq(a.home)
        old_t = g.t.shift(i)
        a[f'same{i}'] = same.astype(float).where(old_t.notna())
        a[f'dt{i}'] = a.t-old_t
        for c in ['xend','yend']:
            old = g[c].shift(i)
            a[c+str(i)] = old.where(same,100-old)
        prev = g.type_id.shift(i)
        for k in ACTIONS:
            a[f'lag{i}kind{k}'] = prev.eq(k)
    X = a[weights('VAEP_refit/vaep_ys')[1]['feature_order']].astype('float32')
    for key in ['s','c']:
        a['p'+key] = predict('VAEP_refit/vaep_y'+key,X)
    a.loc[a.goal_now,['ps','pc']] = [1.,0.]
    a.loc[a.own,['ps','pc']] = [0.,1.]
    same = a.home.eq(g.home.shift())
    pre_s = g.ps.shift().where(same,g.pc.shift())
    pre_c = g.pc.shift().where(same,g.ps.shift())
    valid = g.segment.shift().eq(a.segment) & ~a.restart & (a.t-g.t.shift()).le(20) & ~a.own & ~a.penalty
    d['off'] = (a.ps-pre_s).where(valid)
    d['def'] = (pre_c-a.pc).where(valid)
    d['vaep'] = d.off+d['def']


def score(events,fixtures):
    d = events.loc[events.period_id.isin([1,2])].sort_values(ORDER).reset_index(drop=True)
    if d.duplicated(['match_id','event_id']).any():
        raise ValueError('Evento duplicato')
    d['home'] = d.team_id.eq(d.match_id.map(fixtures.home_team_id))
    if not (d.home | d.team_id.eq(d.match_id.map(fixtures.away_team_id))).all():
        raise ValueError('Squadra estranea alla partita')
    d['t'] = 60*d.minute+d.second
    q = d.qualifier_json.fillna('{}')
    def has(k):
        return q.str.contains('"'+str(k)+'":',regex=False)
    d['shot'] = d.type_id.isin(SHOTS)
    d['own'] = d.type_id.eq(16)&has(28)
    d['penalty'] = d.shot&has(9)
    d['direct'] = has(26)
    d['sot'] = (d.type_id.eq(16)|(d.type_id.eq(15)&~has(82)))&~d.own
    d['overrun'],d['cross'],d['through'],d['big'] = has(211),has(2),has(4),has(214)
    pas = d.type_id.eq(1)
    d['restart_tag'] = np.select([pas&has(5),(pas&has(6))|d.type_id.eq(6),pas&has(107)],
                                  ['indirect_fk','corner','throw_in'],default='')
    d['restart'] = pas & (d.restart_tag.ne('')|has(124)|has(279))
    d['open_pass'] = pas & ~d.restart
    for axis,k in [('ex',140),('ey',141)]:
        d[axis] = pd.to_numeric(q[pas].str.extract(r'"'+str(k)+r'"\s*:\s*"?(-?\d+(?:\.\d+)?)',expand=False),errors='coerce')
    d['context'] = contexts(d)
    shots(d)
    threat(d)
    vaep(d)
    return d


def audit(d):
    orig = pd.read_parquet(V9/'event_models_refresh.parquet').rename(columns={'xt':'xt9'})
    comp = orig.merge(d,on=['match_id','event_id'],validate='1:1',suffixes=('_v9',''))
    print('V9',len(comp),len(orig))
    for k in ['context','xg','psxg','xt9','vaep','off','def']:
        x,y = comp[k+'_v9'],comp[k]
        print(k,x.count(),y.count(),(x.isna()!=y.isna()).sum(),(x!=y)[x.notna()].sum() if k=='context' else (x-y).abs().max())


if __name__=='__main__':
    f = pd.read_parquet(RAW/'verifica/calendario_saudi.parquet').set_index('match_id')
    audit(score(pd.read_parquet(RAW/'parquet/events_Saudi_League.parquet',filters=[('season','=','2026-2027')]),f))
