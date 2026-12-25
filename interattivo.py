"""Rigenera in locale il report interattivo, riutilizzando l'HTML originale come modello."""
from functools import lru_cache
import json
import math
import re
import pandas as pd
from analytics import ROOT,DATA,META

RAW = ROOT/'recupero'
FAMILY = dict(zip([1,3,7,8,12,13,14,15,16,49,50,61],
              'pass dribble tackle interception clearance shot shot shot shot recovery dispossessed miscontrol'.split()))


def available(season):
    return (DATA/'modello_v9.html').exists() and (DATA/season/'campo.parquet').exists()


@lru_cache
def template():
    return (DATA/'modello_v9.html').read_text()


def safe_json(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')


def clean(v):
    return v if pd.notna(v) else None


def records(d,goalmap):
    out = []
    score = cards = 0
    for r in d.itertuples():
        kind = r.type_id
        diff = score if r.home else -score
        evt = dict(id=str(r.event_id),t=kind,p=r.period_id,m=r.minute,s=r.second,team=r.team_id,
                   pid=r.player_id or '',name=r.player_name or '',x=clean(r.x),y=clean(r.y),xx=clean(r.end_x),yy=clean(r.end_y),
                   ok=bool(r.outcome),contact=kind in (1,2,3,7,8,10,11,12,13,14,15,16,41,49,50,54,61),
                   shot=r.shot and not r.own,sot=r.sot,own=r.own,pen=r.penalty,cross=r.cross,restart=r.restart,
                   xg=clean(r.xg),psxg=clean(r.psxg),xt=clean(r.xt),vaep=clean(r.vaep),voff=clean(r.off),vdef=clean(r.defensive),
                   vf=FAMILY.get(kind),ctx=clean(r.context),state=int(diff>0)-int(diff<0),neutral=not diff and not cards)
        out.append(evt)
        cards+=int(r.red)
        if kind==16:
            score+=1 if r.home!=r.own else -1
        if pd.notna(r.psxg):
            goalmap[evt['id']] = dict(gy=r.gy,gz=r.gz,goal=int(kind==16),psxg=r.psxg)
    for i,v in enumerate(out):
        if v['t']!=1 or not v['ok'] or v['xx'] is None or v['yy'] is None:
            continue
        for w in out[i+1:i+9]:
            dt = (w['m']-v['m'])*60+w['s']-v['s']
            if w['p']!=v['p'] or not 0<=dt<=8 or w['restart'] or w['t'] in (4,5,16,30,32):
                break
            if w['contact'] and w['team']!=v['team']:
                break
            if w['t'] not in (1,2,3,13,14,15,16,50,61):
                continue
            if w['pid'] and w['pid']!=v['pid'] and w['x'] is not None and w['y'] is not None and math.hypot((w['x']-v['xx'])*1.05,(w['y']-v['yy'])*.68)<=12:
                v['receiver'],v['receiverName'] = w['pid'],w['name']
            break
    return out


def render(season,team,ids):
    base = DATA/season
    teams = pd.read_parquet(base/'squadre.parquet')
    club = teams[(teams.team==team)&teams.match_id.isin(ids)]
    tid = club.team_id.iat[0]
    matches = club.match_id.tolist()
    l = pd.read_parquet(base/'giocatori.parquet')
    passes=pd.read_parquet(base/'campo.parquet',columns=['match_id','team_id','x','outcome'],filters=[('open_pass','=',True)])
    scopes = {'two':200/3,'half':50,'third':100/3}
    bdp = {'events':[],'scopes':{k:[] for k in scopes},'leagueMatches':teams.match_id.nunique()}
    counts = {}
    for key,cut in scopes.items():
        agg = passes[passes.x.lt(cut)].groupby(['match_id','team_id']).outcome.agg(['size','sum'])
        total = agg.groupby(level=1).sum()
        ng = teams.groupby('team_id').size()
        counts[key] = {(mid,t):dict(n=int(n),k=int(k),rn=int(total.at[t,'size']-n),
                       rk=int(total.at[t,'sum']-k),ng=int(ng[t]-1)) for (mid,t),(n,k) in agg.iterrows()}
    d=pd.read_parquet(base/'campo.parquet',filters=[('match_id','in',matches)]).rename(columns={'def':'defensive'})
    d['home']=d.team_id.eq(d.match_id.map(teams[teams.home].set_index('match_id').team_id))
    d['player_name']=d.player_id.map(l.drop_duplicates('player_id').set_index('player_id').player_name).fillna('')
    payload = dict(**META,team=tid,matches=[],excluded=[],scoreQC=len(matches),modelSource='Pesi V9 · xT originale',
                   source='PannaData · Opta',leagueThrough=club.date.max())
    goalmap = {}
    for mid in matches:
        rows = teams[teams.match_id==mid]
        h,a = rows.sort_values('home',ascending=False).iloc
        game = d[d.match_id==mid]
        assert len(game)>0
        players = [dict(id=r.player_id,name=r.player_name,team=r.team_id,minutes=r.minutes_played,shirt=clean(r.shirt_number))
                   for r in l[l.match_id==mid].itertuples()]
        advanced = {r.team_id:{k:clean(r[k]) for k in META['labels']} for _,r in rows.iterrows()}
        payload['matches'].append(dict(id=mid,date=h.date,home=h.team,away=a.team,h=h.team_id,a=a.team_id,
                                       hs=int(h.gf),**{'as':int(a.gf)},advanced=advanced,lineups=players,events=records(game,goalmap)))
        opponent = a.team_id if tid==h.team_id else h.team_id
        for key in scopes:
            bdp['scopes'][key].append(dict(own=counts[key][mid,opponent],opp=counts[key][mid,tid]))
        bdp['events'].append([[r.x,r.y,r.outcome,r.minute,r.player_name,int(r.team_id==tid),r.period_id] for r in game[game.open_pass].itertuples()])
    name = re.sub(r"[^\w .-]",'',team)
    html = template().replace('dell’Abha','della squadra').replace('all’Abha','alla squadra').replace('l’Abha','la squadra')
    html = re.sub(r'ABHA(?: FC)?|Abha', lambda m: name if m[0]=='Abha' else name.upper(),html)
    html = html.replace('2026/27',season[:4]+'/'+season[-2:])
    if len(matches)==1:
        html=html.replace('Analisi stagionale','Analisi partita').replace('Quadro stagionale','Quadro partita')
        html=html.replace('partite analizzate · fino al','partita analizzata ·').replace('Intera stagione','Partita completa')
        html=html.replace("$('trendMetric').innerHTML=metrics.map","$('match').value='0';$('trendMetric').innerHTML=metrics.map")
    return html.replace('__DATA__',safe_json(payload)).replace('__BDP_DATA__',safe_json(bdp)).replace('__GMDATA__',safe_json(goalmap))
