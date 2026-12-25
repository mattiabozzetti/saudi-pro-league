"""Aggregati per gara. Le finestre e i legami tiro-passaggio seguono la V9."""
from collections import defaultdict
import math
import numpy as np
import pandas as pd
from models import KEY, STOP, CONTACT, SHOTS

PLAYER = KEY+['player_id']
BASE = ['goals','shots','sot','xg','xg_npxg','psxg','xa','buildup','xt_positive','xt_net',
        'xt9','vaep','off','def','valued','passes','completed','progressive','recoveries',
        'high_recoveries','tackles','interceptions','aerial_wins','takeons','saves']


def chains(d):
    """xG Buildup accredita una volta i partecipanti precedenti, esclusi tiratore e ultimo assist."""
    ch = defaultdict(lambda: defaultdict(float))
    extra = np.zeros((len(d),3))
    fields = ['match_id','team_id','period_id','type_id','player_id','outcome','t','restart','own',
              'x','y','ex','ey','context','xg','xt','big','cross','through']
    prev = None
    for r in d[fields].itertuples():
        mid,team,k,t = r.match_id,r.team_id,r.type_id,r.t
        z = ch[mid,team]
        if (mid,r.period_id)!=prev or k in STOP or r.restart or r.own:
            losses,air,prior,history,participants = {},None,None,[],{}
            last,anchors = None,[]
            if prev!=(mid,r.period_id) or k in STOP:
                restarts = []
        prev = (mid,r.period_id)
        if r.restart:
            z['sp_restarts']+=1
            restarts.append((team,t))
        if k==49:
            if team in losses and 0<=t-losses[team]<=8:
                z['regain8']+=1
                losses.pop(team)
            if air is not None and 0<=t-air<=5:
                z['second_ball_wins']+=1
                air = None
        if (k==1 and not r.outcome and not r.restart) or k==50:
            z['losses']+=1
            losses[team] = t
        if (k==44 and r.outcome) or k==12:
            air = t
        if k not in CONTACT:
            continue
        if last!=team and not r.restart and not r.own:
            z['open_sequences']+=1
        if last and last!=team:
            anchors.append(('turnover',team,t))
            z['turnovers_won']+=1
        if k==49:
            anchors.append(('recovery',team,t))
        last = team
        anchors = [a for a in anchors if t-a[2]<=15]
        restarts = [a for a in restarts if t-a[1]<=30]
        xg = r.xg if math.isfinite(r.xg) else 0
        xt = max(0,r.xt)
        if xg or xt:
            for tag,owner,start in anchors:
                if team==owner and t>=start:
                    z[tag+'_xg15']+=xg
                    z[tag+'_xt15']+=xt
        if xg:
            z['sp_linked_xg30']+=xg*sum(team==owner and t>=start for owner,start in restarts)
        if prior and (prior[0]!=team or t-prior[1]>20):
            participants,history = {},[]
        prior = (team,t)
        if k==1:
            if r.outcome and not r.restart and 0<=r.ex<=100 and 0<=r.ey<=100:
                history.append(r)
            else:
                participants,history = {},[]
        if k in SHOTS:
            if r.context in ('open_play','fastbreak') and not r.own:
                p = history[-1] if history else None
                linked = p and 0<=t-p.t<=10 and math.hypot((p.ex-r.x)*1.05,(p.ey-r.y)*.68)<=12
                z['big_chances']+=r.big
                tag = 'unlinked'
                if linked:
                    z['linked_shots']+=1
                    extra[p.Index,0]+=xg
                    extra[p.Index,2]=int(k==16)
                    if p.x>=85 and abs(p.y-50)>=18 and p.ex<p.x-3 and abs(p.ey-50)<18 and p.ex>=70:
                        tag = 'cutback'
                    elif p.cross: tag = 'cross'
                    elif p.through: tag = 'through'
                    elif any(abs(h.ey-h.y)>=50 and t-h.t<=15 for h in history): tag = 'switch'
                    elif p.ex>=200/3 and abs(p.ey-50)<=17: tag = 'central'
                    else: tag = 'other_pass'
                z['xg_'+tag]+=xg
                for pid,i in participants.items():
                    if pid!=r.player_id and not (linked and pid==p.player_id):
                        extra[i,1]+=xg
            history,participants = [],{}
            if k==16:
                losses,air = {},None
        elif r.player_id and not r.restart and r.outcome and k in (1,3,7,8,49):
            participants[r.player_id] = r.Index
    d[['xa','buildup','link_goal']] = extra
    d['link_goal']=d.link_goal.astype(bool)
    tab = pd.DataFrame.from_dict(ch,orient='index').rename_axis(KEY)
    cols = ('open_sequences turnovers_won regain8 losses second_ball_wins linked_shots big_chances '
            'xg_cross xg_cutback xg_through xg_central xg_switch xg_unlinked sp_restarts sp_linked_xg30 '
            'recovery_xt15 recovery_xg15 turnover_xt15 turnover_xg15').split()
    return tab.reindex(columns=cols).fillna(0)


def pct(x,y):
    return 100*x/y.where(y>0)


def aggregate(d,fx,l):
    seq = chains(d)
    k,ok,p = d.type_id,d.outcome.eq(1),d.open_pass
    done = p&ok
    dx,dy = d.end_x-d.x,d.end_y-d.y
    long = np.hypot(dx*1.05,dy*.68)>=30
    defense = k.isin([7,8,45])|(k.eq(4)&~ok)
    buildup = p&d.x.lt(40)&d.ex.between(0,100)&d.ey.between(0,100)
    dribble = k.eq(3)&~d.overrun
    xt = d.xt.clip(lower=0)
    v = d[PLAYER+['xg','psxg','xa','buildup','xt9','vaep','off','def']].assign(
        goals=k.eq(16)&~d.own, shots=d.shot&~d.own,sot=d.sot,xg_npxg=d.xg.where(~d.penalty),
        xt_positive=xt,xt_net=d.xt,valued=d.vaep.notna(),passes=p,completed=done,
        progressive=done&dx.ge(20),recoveries=k.eq(49),high_recoveries=k.eq(49)&d.x.ge(60),
        tackles=k.eq(7),interceptions=k.eq(8),aerial_wins=k.eq(44)&ok,takeons=dribble&ok,saves=k.eq(10))
    indiv = v.groupby(PLAYER,sort=False)[BASE].sum()
    l = l.loc[l.minutes_played.gt(0),PLAYER+['player_name','position','position_side','is_starter','minutes_played','shirt_number']]
    l = l.merge(indiv,on=PLAYER,how='left',validate='1:1')
    l[BASE] = l[BASE].fillna(0.)
    l['team'] = np.where(l.team_id.eq(l.match_id.map(fx.home_team_id)),l.match_id.map(fx.home_team),l.match_id.map(fx.away_team))
    wide = l.position_side.isin(['Left','Right'])
    l['role'] = np.select([l.position.eq('Goalkeeper'),l.position.eq('Wing Back')|(l.position.eq('Defender')&wide),
                           l.position.eq('Defender'),l.position.eq('Striker'),l.position.eq('Substitute'),wide,
                           l.position.eq('Attacking Midfielder')],
                          ['Portieri','Terzini','Centrali','Punte','N.d.','Esterni','Trequartisti'],default='Centrocampisti')
    v = v.drop(columns='player_id').assign(
        long=p&long,prog=p&dx.ge(20),final=p&d.end_x.ge(66.67),switch=p&dy.abs().ge(50),
        tilt=done&d.x.ge(200/3),deep=done&d.x.lt(60),high=defense&d.x.ge(40),
        def_pos=d.x.where(defense),def_n=defense,build=buildup,build_long=buildup&long,build_fail=buildup&~ok,
        bdp_n=p&d.x.lt(200/3),bdp_k=done&d.x.lt(200/3),aerials=k.eq(44),dribbles=dribble,
        retained=k.eq(7)&ok,clearances=k.eq(12),xt_final_third=xt.where(d.end_x.ge(66.67)),
        xt_central_final_third=xt.where(d.end_x.ge(66.67)&d.end_y.between(33,67)),
        xt_failed_loss=-d.xt.where(~ok),xt_completed_negative=-d.xt.clip(upper=0).where(ok),
        xt9_positive=d.xt9.clip(lower=0))
    for ctx in ['open_play','fastbreak','corner','indirect_fk','direct_fk','throw_in','penalty']:
        v['xg_'+ctx] = d.xg.where(d.context.eq(ctx))
    a = v.groupby(KEY,sort=False).sum().join(seq).reset_index()
    a['home'] = a.team_id.eq(a.match_id.map(fx.home_team_id))
    for label,field in [('team','team'),('opp','team'),('gf','score'),('ga','score')]:
        home = a.home if label in ['team','gf'] else ~a.home
        a[label] = np.where(home,a.match_id.map(fx['home_'+field]),a.match_id.map(fx['away_'+field]))
    a[['gf','ga']] = a[['gf','ga']].astype(int)
    a['points'] = np.select([a.gf>a.ga,a.gf==a.ga],[3,1],0)
    a['date'] = a.match_id.map(fx.match_date).str[:10]
    a['round'] = a.match_id.map(fx.match_week)
    a['xg_setpiece'] = a.xg_corner+a.xg_direct_fk+a.xg_indirect_fk+a.xg_throw_in
    a['open_xg'] = a.xg_open_play+a.xg_fastbreak
    a['style_pass_share'] = pct(a.passes,a.groupby('match_id').passes.transform('sum'))
    a['field_tilt'] = pct(a.tilt,a.groupby('match_id').tilt.transform('sum'))
    a['def_action_height'] = a.def_pos/a.def_n.replace(0,np.nan)
    a['second_ball_win_pct'] = pct(a.second_ball_wins,a.groupby('match_id').second_ball_wins.transform('sum'))
    for col,num,den in [('style_long','long','passes'),('style_progress','prog','passes'),
                        ('style_final_third','final','passes'),('style_switch','switch','passes'),
                        ('execution_pass_accuracy','completed','passes'),('xt_per100','xt_positive','passes'),
                        ('aerial_win_pct','aerial_wins','aerials'),('dribble_success_pct','takeons','dribbles'),
                        ('tackle_retained_pct','retained','tackles'),('regain8_pct','regain8','losses'),
                        ('open_xg_per100_seq','open_xg','open_sequences'),('open_xt_per100_seq','xt_positive','open_sequences'),
                        ('sp_xg_per100_30','sp_linked_xg30','sp_restarts')]:
        a[col] = pct(a[num],a[den])
    assert a.groupby('match_id').size().eq(2).all() and len(a)==2*len(fx)
    ref = a.groupby('team_id')[['bdp_k','bdp_n']].transform('sum')
    a['bdp_expected'] = a.bdp_n*(ref.bdp_k-a.bdp_k)/(ref.bdp_n-a.bdp_n).replace(0,np.nan)
    b = a.merge(a[['match_id','home']].assign(home=~a.home,idx=a.index),on=['match_id','home'],validate='1:1').sort_values('idx')
    b.index = a.index
    a['ppda'] = b.deep/a.high.replace(0,np.nan)
    a['xga'],a['psxga'],a['opp_vaep'] = b.xg,b.psxg,b.vaep
    a['high_recoveries_per100'] = pct(a.high_recoveries,b.passes)
    a['opponent_build_long_pct'] = pct(b.build_long,b.build)
    a['opponent_build_failure_pct'] = pct(b.build_fail,b.build)
    a['bdp'] = pct(b.bdp_expected-b.bdp_k,b.bdp_expected)
    a['xgd'] = a.xg-a.xga
    a['vaep_diff'] = a.vaep-a.opp_vaep
    actions = d.loc[d.shot&~d.own,['match_id','team_id','player_id','player_name','minute','period_id','second','x','y','context','xg','psxg','sot','type_id']].copy()
    return a.sort_values('date'),l,actions
