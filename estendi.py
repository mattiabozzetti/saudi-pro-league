"""Trasforma una stagione verificata in mappe, collegamenti e indicatori aggregabili."""
import numpy as np
import pandas as pd
from models import RAW, KEY, STOP
from statistiche import PLAYER


def box(x,y):
    return (x>=100-16.5/1.05)&(abs(y-50)<=20.16/.68)


def progressive(x,y,u,v):
    # Riduzione della distanza euclidea dalla porta e della distanza dal fondo.
    return (np.hypot((100-u)*1.05,(50-v)*.68)<=.75*np.hypot((100-x)*1.05,(50-y)*.68)) & (u-x>=.1*(100-x)) & (u>x)


def expected_points(d,t):
    # Distribuzioni esatte di Poisson binomiale, indipendenza fra le conclusioni.
    scores={}
    for key,g in d[d.xg.notna()].groupby(KEY):
        p=np.array([1.])
        for x in g.xg:
            p=np.convolve(p,[1-x,x])
        scores[key]=p
    xp={}
    for mid,g in t.groupby('match_id'):
        a,b=g.team_id
        p=np.outer(scores.get((mid,a),[1.]),scores.get((mid,b),[1.]))
        xp[mid,a]=3*np.tril(p,-1).sum()+p.trace()
        xp[mid,b]=3*np.triu(p,1).sum()+p.trace()
    return [xp[m,j] for m,j in zip(t.match_id,t.team_id)]


def keepers(d,l,qual):
    # Segui gli ingressi della riserva e interrompi l'attribuzione nei vuoti da espulsione.
    active={(r.match_id,r.team_id):r.player_id for r in l[l.position.eq('Goalkeeper')].itertuples()}
    opponent={(mid,a):b for mid,g in l.groupby('match_id') for a in g.team_id.unique() for b in g.team_id.unique() if a!=b}
    incoming=d.type_id.eq(19)&qual.str.contains('"44":"Goalkeeper"',regex=False)
    red=d.type_id.eq(17)&qual.str.contains(r'"(?:32|33)"\s*:')
    masks=d.shot|incoming|red|d.type_id.eq(18)
    attribution={}
    subs=set()
    for r in d.loc[masks,['match_id','team_id','type_id','player_id','own']].itertuples():
        key=(r.match_id,r.team_id)
        if r.type_id==19:
            active[key]=r.player_id
            subs.add((*key,r.player_id))
        elif r.type_id in (17,18):
            if active.get(key)==r.player_id:
                active.pop(key,None)
        else:
            against=r.team_id if r.own else opponent[key]
            attribution[r.Index]=(against,active.get((r.match_id,against)))
    l.loc[pd.MultiIndex.from_frame(l[PLAYER]).isin(subs),'role']='Portieri'
    shots=d.loc[list(attribution)].copy()
    shots[['team_id','keeper']]=pd.DataFrame.from_dict(attribution,orient='index')
    d['keeper']=shots.keeper
    shots['player_id']=shots.keeper
    goal=shots.type_id.eq(16)
    eligible=shots.psxg.notna()
    g=shots[PLAYER].assign(faced=shots.sot, saves=shots.sot&~goal, conceded=goal,
        faced_xg=shots.xg, faced_npxg=shots.xg.where(~shots.penalty), faced_ps=shots.psxg, eligible=eligible, ps_goals=eligible&goal,
        prevented=shots.psxg-(goal&eligible).astype(float), penalties_faced=shots.penalty,
        penalties_saved=shots.penalty&shots.sot&~goal,box_faced=shots.sot&box(shots.x,shots.y))
    return g.groupby(PLAYER).sum()


def connections(d):
    # Primo contatto della stessa squadra vicino alla destinazione entro 8 secondi.
    k=d.type_id
    valid=k.isin([1,2,3,4,5,7,8,10,11,12,13,14,15,16,41,49,50,54,61,*STOP])
    a=d[valid]
    b=a.shift(-1)
    span=b.t-a.t
    same=a.match_id.eq(b.match_id)&a.period_id.eq(b.period_id)&a.team_id.eq(b.team_id)&~b.restart.eq(True)
    touch=same&b.type_id.isin([1,2,3,13,14,15,16,50,61])&b.player_id.notna()
    length=np.hypot((a.end_x-b.x)*1.05,(a.end_y-b.y)*.68)
    receive=touch&span.between(0,8)&a.type_id.eq(1)&a.outcome.eq(1)&a.player_id.ne(b.player_id)&length.le(12)
    d['receiver']=b.player_id.where(receive)
    # Conduzione stimata fra ricezione e prossimo tocco o due tocchi dello stesso calciatore.
    selfmove=touch&a.type_id.isin([3,7,8,49])&a.outcome.eq(1)&a.player_id.eq(b.player_id)
    u=a.end_x.where(receive,a.x)
    v=a.end_y.where(receive,a.y)
    dist=np.hypot((u-b.x)*1.05,(v-b.y)*.68)
    run=(selfmove|receive)&span.between(1,8)&dist.between(3,40)&(dist<=span*10)
    ids=b.index[1:][run.iloc[:-1].to_numpy()]
    for key,vals in [('cx',u),('cy',v)]:
        d[key]=np.nan
        d.loc[ids,key]=vals.loc[run].values
    grid=pd.read_csv(next((RAW/'sorgenti').glob('*/zekri_value/xt_grid.csv'))).sort_values('cell').fixed.to_numpy()
    def value(x,y):
        return grid[(x*.12).astype(int).clip(0,11)+12*(y*.08).astype(int).clip(0,7)]
    r=d.loc[ids]
    d['carry_xt']=np.nan
    d.loc[ids,'carry_xt']=value(r.x,r.y)-value(r.cx,r.cy)
    received=d[d.receiver.notna()&d.open_pass]
    return received[KEY].assign(player_id=received.receiver,received=1,recv_xt=received.xt.clip(lower=0),
        recv_final=received.end_x.ge(200/3),recv_box=box(received.end_x,received.end_y)).groupby(PLAYER).sum()


def sequences(d):
    # Blocchi di controllo e produzione dopo recupero. Le rimesse sono trattate separatamente.
    a=d[d.type_id.isin([1,3,7,8,10,11,12,13,14,15,16,49,50,61,*STOP])].copy()
    start=a.match_id.ne(a.match_id.shift())|a.period_id.ne(a.period_id.shift())|a.team_id.ne(a.team_id.shift())|a.restart|a.t.diff().gt(20)|a.type_id.shift().isin([*STOP,16])|a.type_id.isin(STOP)
    group=start.cumsum()
    first=a.groupby(group).t.transform('first')
    n=(a.open_pass&a.outcome.eq(1)).groupby(group).transform('sum')
    d['build_seq']=start&a.x.lt(40)&n.ge(5)&~a.type_id.isin(STOP)
    d['build_shot']=d.build_seq & a.shot.groupby(group).transform('max')
    d['build_exit']=d.build_seq & a.x.ge(200/3).groupby(group).transform('max')
    d['after_xg']=a.xg.where(a.t-first<=15,0).groupby(group).transform('sum').where(start&a.type_id.eq(49))
    d['restart_xg']=a.xg.where(a.t-first<=30,0).groupby(group).transform('sum').where(a.restart)
    d['restart_shots']=a.shot.where(a.t-first<=30,False).groupby(group).transform('sum').where(a.restart)
    for k in ['build_seq','build_shot','build_exit']:
        d[k]=d[k].eq(True)
    # Reazione difensiva osservata, senza confonderla con pressione da tracking.
    loss=((d.open_pass&d.outcome.eq(0))|d.type_id.eq(50))&d.x.ge(60)
    action=d.type_id.isin([7,8,45,49])|(d.type_id.eq(4)&d.outcome.eq(0))
    next_action=d.t.where(action).groupby([d.match_id,d.team_id,d.period_id]).bfill()
    d['high_loss']=loss
    d['react6']=loss&(next_action-d.t).between(0,6)


def extend(d,t,l,raw,season):
    k=d.type_id
    ids=d[k.isin([1,13,14,15,16,17,19])][['match_id','event_id']]
    if 'qualifier_json' in d:
        q=d.qualifier_json.fillna('')
    else:
        source=pd.read_parquet(raw/'parquet/events_Saudi_League.parquet',columns=['match_id','event_id','qualifier_json'],
           filters=[('season','=',season),('type_id','in',[1,13,14,15,16,17,19]),('period_id','in',[1,2])])
        q=ids.join(source.set_index(['match_id','event_id']),on=['match_id','event_id'],validate='1:1').qualifier_json.reindex(d.index).fillna('')
    def has(n):
        return q.str.contains('"'+str(n)+'":',regex=False)
    def coord(n):
        return pd.to_numeric(q[d.shot].str.extract('"'+str(n)+r'":\s*"?([\d.]+)',expand=False),errors='coerce')
    d['gy'],d['gz']=coord(102),coord(103)
    gk=keepers(d,l,q)
    received=connections(d)
    sequences(d)
    p,ok=d.open_pass,d.outcome.eq(1)
    x,y,u,v=d.x,d.y,d.end_x,d.end_y
    done=p&ok
    shot=d.shot&~d.own
    goal=k.eq(16)&~d.own
    dr=k.eq(3)&~d.overrun
    d['dribble']=dr
    d['prog']=p&progressive(x,y,u,v)
    d['long']=p&(np.hypot((u-x)*1.05,(v-y)*.68)>=30)
    d['cutback']=p&x.ge(85)&(y-50).abs().ge(18)&u.lt(x-3)&(v-50).abs().lt(18)&u.ge(70)
    d['into_box']=p&~box(x,y)&box(u,v)
    d['final']=p&x.lt(200/3)&u.ge(200/3)
    d['carry_box']=~box(d.cx,d.cy)&box(x,y)&d.cx.notna()
    d['carry_prog']=progressive(d.cx,d.cy,x,y)
    d['dead']=np.select([k.eq(1)&has(n) for n in (6,5,107,124,279)],['Corner','Punizione','Rimessa','Rinvio','Inizio'],default='')
    d['blocked']=k.eq(15)&has(82)
    d['yellow']=k.eq(17)&has(31)
    d['red']=k.eq(17)&(has(32)|has(33))
    d['head']=shot&has(15)
    d['duel']=k.isin([7,45])
    d['defence']=k.isin([7,8,12,45,49])|(k.eq(4)&~ok)
    # Abbina soltanto un intervento avversario univoco a un tiro bloccato.
    blocks=d.loc[d.blocked,['match_id','period_id','team_id','t','xg']].reset_index(names='shot_index')
    interventions=d.loc[k.eq(10),['match_id','period_id','team_id','t']].reset_index(names='def_index')
    pairs=blocks.merge(interventions,on=['match_id','period_id'],suffixes=('_a','_b'))
    pairs=pairs[(pairs.team_id_a!=pairs.team_id_b)&((pairs.t_a-pairs.t_b).abs()<=1)]
    pairs=pairs[~pairs.shot_index.duplicated(keep=False)&~pairs.def_index.duplicated(keep=False)]
    d['block_xg']=pairs.set_index('def_index').xg
    # Link esplicito da chains, anche per il passaggio decisivo.
    d['keypass']=d.xa.gt(0)
    d['assist']=d.keypass&d.link_goal
    d['pass_box']=p&box(u,v)
    d['zone14']=p&u.between(66.67,84.28)&v.between(33.33,66.67)
    d['switch']=p&(v-y).abs().ge(50)
    d['forward']=p&u.gt(x)
    d['xplus']=d.xt.clip(lower=0)
    d['vaep_pos']=d.vaep.clip(lower=0)
    d['vaep_neg']=d.vaep.clip(upper=0)
    d['launch']=d.dead.eq('Rinvio')
    np_shot=shot&~d.penalty
    z=d[PLAYER].assign(np_goals=goal&~d.penalty,np_shots=np_shot,pen_shots=shot&d.penalty,pen_goals=goal&d.penalty,
        header=d['head'],headed_goals=d['head']&goal,blocked=d.blocked,big_shots=d.big&shot,box_shots=shot&box(x,y),
        post=k.eq(14),xg_fast=d.xg.where(d.context.eq('fastbreak')),xg_op=d.xg.where(d.context.isin(['open_play','fastbreak'])),
        xg_set=d.xg.where(d.context.isin(['corner','indirect_fk','direct_fk','throw_in'])),
        finishing=goal.astype(float)-d.xg.fillna(0),sga=d.psxg.fillna(0)-d.xg.where(np_shot,0),
        keypasses=d.keypass,assists=d.assist,xa_cross=d.xa.where(d.cross),contributions=d.buildup.gt(0),
        prog_try=d.prog,prog_ok=d.prog&ok,prog20=p&(u-x>=20),forwards=d.forward,forward_ok=d.forward&ok,
        longs=d.long,long_ok=d.long&ok,crosses=p&d.cross,cross_ok=done&d.cross,throughs=p&d.through,through_ok=done&d.through,
        switches=d['switch']&ok,cutbacks=d.cutback&ok,final_pass=d.final&ok,box_pass=d.pass_box&ok,entries=d.into_box&ok,
        zone14=d.zone14&ok,pass_metres=np.hypot((u-x)*1.05,(v-y)*.68).where(p),advanced_m=((u-x)*1.05).clip(lower=0).where(done),
        all_pass=k.eq(1),all_ok=k.eq(1)&ok,xt_loss=-d.xt.clip(upper=0),vaep_pos=d.vaep_pos,vaep_neg=d.vaep_neg,
        carries=d.cx.notna(),carry_metres=np.hypot((x-d.cx)*1.05,(y-d.cy)*.68),carry_progress=d.carry_prog,
        carry_box=d.carry_box,carry_xt=d.carry_xt,carry_plus=d.carry_xt.clip(lower=0),dribbles=dr,dispossessed=k.eq(50),bad_touch=k.eq(61),
        tackle_won=k.eq(7)&ok,duels=d.duel,aerial=k.eq(44),clearance=k.eq(12),fouls=k.eq(4)&~ok,fouled=k.eq(4)&ok,
        yellow=d.yellow,red=d.red,def_events=d.defence,def_blocks=d.block_xg.notna(),block_xg=d.block_xg,
        high_xg=d.after_xg.where(x.ge(60)),recovery_xg=d.after_xg,high_loss=d.high_loss,react6=d.react6,
        corners=d.dead.eq('Corner'),free_kicks=d.dead.eq('Punizione'),throws=d.dead.eq('Rimessa'),goal_kick=d.launch,
        gk_short=d.launch&u.lt(40),gk_ok=d.launch&ok,claims=k.eq(11),punches=k.eq(41),sweeps=k.eq(59),pickups=k.eq(52))
    extras=z.groupby(PLAYER,sort=False).sum().join(received,how='outer').join(gk,how='outer')
    l=l.drop(columns=['saves']).join(extras,on=PLAYER,validate='1:1')
    l[extras.columns]=l[extras.columns].fillna(0)
    l['clean_sheet']=(l.role.eq('Portieri')&l.minutes_played.ge(90)&l.conceded.eq(0)).astype(int)
    # Linee stimate dai ruoli iniziali, nessuna ricostruzione delle posizioni senza palla.
    lineup=l[l.is_starter&l.position.ne('Goalkeeper')]
    positions=['Defender','Wing Back','Defensive Midfielder','Midfielder','Attacking Midfielder','Striker']
    lines=lineup.groupby(KEY+['position']).size().unstack(fill_value=0).reindex(columns=positions,fill_value=0)
    lines['Midfielder']+=lines.pop('Wing Back')
    shape=lines.apply(lambda row:'-'.join(str(n) for n in row if n) if row.sum()==10 else 'N.d.',axis=1)
    t=t.join(shape.rename('shape_start'),on=KEY)
    t['xp']=expected_points(d,t)
    metrics=z.drop(columns='player_id').groupby(KEY).sum()
    t=t.join(metrics[metrics.columns.difference(t.columns)],on=KEY)
    t=t.join(d.groupby(KEY)[['build_seq','build_shot','build_exit','after_xg']].sum(),on=KEY)
    cols='event_id off def block_xg match_id team_id player_id period_id minute second type_id outcome x y end_x end_y cx cy carry_xt carry_box carry_prog receiver keeper gy gz shot own penalty sot big open_pass restart cross through context xg psxg xt vaep xa buildup dribble prog long cutback into_box final dead blocked yellow red head duel defence keypass assist pass_box zone14 switch forward xplus launch high_loss react6 build_seq build_shot build_exit after_xg restart_xg restart_shots'.split()
    field=d[cols].copy()
    for c in field.select_dtypes('float64'):
        field[c]=field[c].astype('float32')
    for c in ['minute','second','period_id','type_id','outcome']:
        field[c]=field[c].astype('int16')
    from catene import enrich
    return t,enrich(l,field),field
