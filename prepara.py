"""Precalcolo per stagione. L'app pubblicabile legge solo data/."""
import os
os.environ.setdefault("OMP_NUM_THREADS","3")
import argparse
import json
from pathlib import Path
import pandas as pd
from models import ROOT,RAW,score,audit,V9

CACHE = RAW/'calcolati'
DATA = ROOT/'data'


def save(frame,path):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp = path.with_suffix('.tmp')
    frame.to_parquet(tmp,index=False,compression='zstd')
    tmp.replace(path)


def build(seasons, events_only=False, reuse=False, *, raw=RAW, data=DATA):
    f = pd.read_parquet(raw/'verifica/calendario_saudi.parquet').set_index('match_id',verify_integrity=True)
    checks = pd.read_csv(raw/'verifica/partite.csv',index_col='match_id')
    f = f.join(checks[['idonea','eventi']]).query("match_status=='Played'").sort_values('match_date')
    l = pd.read_parquet(raw/'verifica/formazioni_saudi.parquet')
    for s in seasons or sorted(f.season.unique(),reverse=True):
        season = f[f.season.eq(s)]
        fx = season[season.idonea.eq(True)]
        if fx.empty:
            raise ValueError(f'Stagione assente o senza gare valide: {s}')
        path = raw/'calcolati'/f'{s}.parquet'
        print(s,len(fx),flush=True)
        if reuse and path.exists():
            d = pd.read_parquet(path)
            assert set(d.match_id)==set(fx.index)
        else:
            e = pd.read_parquet(raw/'parquet/events_Saudi_League.parquet',filters=[('season','=',s)])
            d = score(e[e.match_id.isin(fx.index)],fx)
            if s=='2026-2027':
                audit(d)
            save(d.drop(columns=['qualifier_json','competition','season','restart_tag','direct']),path)
        if not events_only:
            from statistiche import aggregate
            squadre,players,actions = aggregate(d,fx,l[l.match_id.isin(fx.index)].copy())
            from estendi import extend
            squadre,players,field = extend(d,squadre,players,raw,s)
            for key,table in [('campo',field),('squadre',squadre),('giocatori',players),('azioni',actions)]:
                save(table,data/s/(key+'.parquet'))
            meta = dict(stagione=s,partite=len(fx),eventi=int(fx.eventi.sum()),ultima=fx.match_date.max()[:10],
                        eccezioni=season[~season.index.isin(fx.index)][['match_date','home_team','away_team']].values.tolist())
            (data/s/'info.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
    t = (V9/'Abha_V9_IT.html').read_text()
    meta,_ = json.JSONDecoder().raw_decode(t.split('const DATA=',1)[1])
    data.mkdir(exist_ok=True)
    (data/'metriche.json').write_text(json.dumps({k:meta[k] for k in ('labels','groups')},indent=2))


if __name__=='__main__':
    a = argparse.ArgumentParser()
    a.add_argument('seasons',nargs='*')
    a.add_argument('--solo-eventi',action='store_true')
    a.add_argument('--riusa-eventi',action='store_true')
    args = a.parse_args()
    build(args.seasons,args.solo_eventi,args.riusa_eventi)
