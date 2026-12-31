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
    return six_inputs(result, field) if "end_x" in field else result


def six_inputs(l, field):
    """Totali per giocatore-partita, prima dei filtri per club o giocatore."""
    stop = {2,4,5,6,27,30,58}
    a = field.loc[field.type_id.isin(stop | {1,3,7,8,10,11,12,13,14,15,16,44,49,50,61}),
                  COLUMNS+['end_x','end_y']].reset_index(drop=True)
    t = a.minute.astype('int32')*60+a.second
    reset = (a.match_id.ne(a.match_id.shift()) | a.period_id.ne(a.period_id.shift())
             | a.dead.ne('') | a.context.isin(['direct_fk','penalty'])
             | a.type_id.isin(stop) | a.type_id.shift().isin(stop | {16}) | ~t.diff().between(0,20))
    phase = reset.cumsum()
    # Il duello aereo vinto e la respinta restano validi anche se cambia squadra.
    air = a.type_id.eq(12) | (a.type_id.eq(44) & a.outcome.eq(1))
    marker = t.where(air).groupby(phase).ffill()
    regain = a.type_id.eq(49)
    candidate = regain & (t-marker).between(0,5)
    won = candidate & candidate.groupby([phase,air.cumsum()]).cumsum().eq(1)
    # Il primo evento utile dopo la battuta, ignorando il lato perdente del duello.
    visible = a.type_id.ne(44) | a.outcome.eq(1)
    nxt = a.index.to_series().where(visible).bfill().shift(-1)
    corner = a.dead.eq('Corner')
    inside = a.end_x.between(100-16.5/1.05,100) & ((a.end_y-50).abs()*.68).le(20.16)
    known = (corner & inside & nxt.map(phase).eq(phase) & (nxt.map(t)-t).between(0,8)
             & nxt.map(a.team_id).notna() & nxt.map(a.player_id).notna())
    contacts = a[KEY].assign(contact_known=known,contact_won=known & nxt.map(a.team_id).eq(a.team_id)).groupby(KEY).sum()

    # Gli eventi 44 non spezzano la catena di controllo.
    b = a[a.type_id.ne(44)]
    clock = t.loc[b.index]
    boundary = (phase.loc[b.index].diff().ne(0) | b.team_id.ne(b.team_id.shift())
                | ~clock.diff().between(0,20))
    group = boundary.cumsum()
    elapsed = clock-clock.groupby(group).transform('first')
    shot = b.xg.where(b.shot & ~b.own,0).fillna(0)
    start = b.dead.groupby(group).transform('first')
    corner_value = shot.where(start.eq('Corner') & elapsed.le(30),0).groupby(group).transform('sum')
    ball = won.loc[b.index]
    window = (boundary | ball).cumsum()
    second = ball.groupby(window).transform('first') & (clock-clock.groupby(window).transform('first')).le(10)
    values = b[KEY].assign(corner_created=corner_value.where(b.dead.eq('Corner'),0),
                           second_xg=shot.where(second,0)).groupby(KEY).sum()

    recovery = b.type_id.isin([49,8,7]) & b.outcome.eq(1)
    part = (boundary | recovery).cumsum()
    transition = recovery.groupby(part).transform('first') & (clock-clock.groupby(part).transform('first')).le(12)
    # Richiediamo progressione positiva o tiro, per escludere i recuperi sterili.
    attack = transition & ((b.xplus.gt(0) | b.shot) & transition).groupby(part).transform('max')
    links = b.loc[attack,KEY].assign(seq=part[attack]).dropna().drop_duplicates()
    involved = links.groupby(KEY).size().rename('breaks_in')
    total = links.groupby(KEY[:2]).seq.nunique().rename('breaks_team')
    shared = links[links.seq.duplicated(keep=False)].groupby(KEY[:2]).seq.nunique().rename('breaks_shared')
    extra = pd.concat([contacts,values,involved],axis=1)
    cols = list(extra)+['breaks_team','breaks_shared']
    out = l.drop(columns=cols,errors='ignore').join(extra,on=KEY).join(total,on=KEY[:2]).join(shared,on=KEY[:2])
    out[cols] = out[cols].fillna(0).astype('float32')
    return out
