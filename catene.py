"""Contributi individuali da eventi ordinati di entrambe le squadre."""
import pandas as pd

KEY = ['match_id','team_id','player_id']
CHAINS = ['xg_chain','xt_chain','xg_chain_fast','xt_chain_fast']
COLUMNS = 'match_id period_id team_id player_id minute second type_id outcome dead shot own context xg xplus'.split()


def enrich(l, field):
    stop = {2,4,5,6,27,30,58}
    a = field.loc[field.type_id.isin(stop | {1,3,7,8,10,11,12,13,14,15,16,49,50,61}), COLUMNS].reset_index(drop=True)
    t = a.minute.astype('int32')*60+a.second
    restart = a.dead.ne('') | a.context.isin(['direct_fk','penalty'])
    boundary = (a[KEY[:2]+['period_id']].ne(a[KEY[:2]+['period_id']].shift()).any(axis=1)
                | restart | ~t.diff().between(0,20) | a.type_id.isin(stop)
                | a.type_id.shift().isin(stop | {16}))
    group = boundary.cumsum()
    elapsed = t-t.groupby(group).transform('first')
    shot = a.shot & ~a.own
    xg = a.xg.where(shot,0).fillna(0)
    fk = a.context.eq('indirect_fk')
    second = (a.dead.shift(2).eq('Punizione') & group.eq(group.shift(2))
              & ~a.shot.shift(fill_value=False) & elapsed.le(30))
    shots = a[KEY].assign(
        xg_corner=xg.where(a.context.eq('corner'),0),
        xg_fk=xg.where(fk | a.context.eq('direct_fk'),0),
        xg_direct_fk=xg.where(a.context.eq('direct_fk'),0),
        xg_indirect_fk=xg.where(fk,0),
        xg_fk_second=xg.where(fk & second,0),
        xg_throw_in=xg.where(a.context.eq('throw_in'),0),
    ).groupby(KEY).sum()

    def credit(ids, mask):
        # Una riga per partecipante per sequenza, anche con più passaggi.
        b = a.loc[mask,KEY].assign(seq=ids[mask],g=xg[mask],v=a.xplus[mask].fillna(0))
        values = b.groupby('seq')[['g','v']].sum()
        links = b.drop_duplicates(['seq','player_id'])[KEY+['seq']]
        return links.join(values,on='seq').groupby(KEY)[['g','v']].sum()

    valid = ~a.type_id.isin(stop) & ~a.context.eq('penalty')
    full = credit(group,valid)
    full.columns = CHAINS[:2]
    recovery = a.type_id.isin([49,8,7]) & a.outcome.eq(1)
    sub = (boundary | recovery).cumsum()
    fast = recovery.groupby(sub).transform('first') & (t-t.groupby(sub).transform('first')).le(12)
    counters = credit(sub,valid & fast)
    counters.columns = CHAINS[2:]
    extra = pd.concat([shots,full,counters],axis=1)
    result = l.drop(columns=extra.columns,errors='ignore').join(extra,on=KEY,validate='m:1')
    result[extra.columns] = result[extra.columns].fillna(0).astype('float32')
    return result
