import re
import unittest
import pandas as pd
import campo
import report
from analytics import DATA,players,percentiles,ROLE,LABELS,GK
from viste import club_window,paired_maps,player_window
from ranking import distribution_figure


class TestViste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        season='2026-2027'
        cls.t,cls.l,cls.shots=[pd.read_parquet(DATA/season/(n+'.parquet')) for n in ('squadre','giocatori','azioni')]
        cls.match=cls.t[cls.t.match_id.eq(cls.t.iloc[-1].match_id)]
        cls.d=campo.read_field(season,cls.match.match_id,cls.l)
        cls.sides=[(r.team_id,r.team,cls.d[cls.d.team_id.eq(r.team_id)]) for r in cls.match.itertuples()]

    def test_finestre(self):
        for size in (1,3,5,10):
            t,l,s,first,last=club_window(self.t,self.l,self.shots,'Abha FC',size,self.t.date.min(),self.t.date.max())
            g=t[t.team.eq('Abha FC')]
            self.assertEqual(len(g),size)
            self.assertEqual((g.date.min(),g.date.max()),(first,last))
            self.assertEqual(set(l.match_id),set(t.match_id))
            self.assertEqual(set(s.match_id),set(t.match_id))
            club=players(l[l.team.eq('Abha FC')],False)
            for average in (True,False):
                html=report.squad(t,'Abha FC',club,s,True,average)
                val=report.fmt(g.xg.mean() if average else g.xg.sum())
                self.assertIn(f'<div class="k">xG</div><div class="num">{val}</div>',html)
                club_map,opponent_map=html.split('Tiri avversari')
                self.assertEqual(club_map.count('class="shot-point"'),int(g.shots.sum()))
                self.assertEqual(opponent_map.count('class="shot-point"'),len(s[s.match_id.isin(g.match_id)])-int(g.shots.sum()))
                npval=report.fmt(g.xg_npxg.mean() if average else g.xg_npxg.sum())
                self.assertIn(f'<div class="k">npxG</div><div class="num">{npval}</div>',html)

    def test_presenze(self):
        dates=self.t.drop_duplicates('match_id').set_index('match_id').date
        for size in (1,3,5,10):
            l=player_window(self.t,self.l.sample(frac=1,random_state=5),size)
            p=players(l,False)
            self.assertLessEqual(p.games.max(),size)
            for keeper in (True,False):
                ref=p[p.role.eq('Portieri')==keeper]
                who=ref.index[0]
                rows=self.l[self.l.player_id.eq(who)]
                last=rows.assign(day=rows.match_id.map(dates)).sort_values('day').tail(size)
                self.assertEqual(set(last.match_id),set(l.loc[l.player_id.eq(who),'match_id']))
                self.assertEqual(p.at[who,'minutes'],last.minutes_played.sum())
                self.assertAlmostEqual(p.at[who,'xg_npxg'],last.xg_npxg.sum())

    def test_cambi(self):
        for tid,name,z in self.sides:
            roster=self.l[(self.l.team_id==tid)&self.l.match_id.isin(z.match_id)]
            starters=set(roster.loc[roster.is_starter,'player_id'])
            self.assertEqual(len(starters),11)
            all_pass=campo.pass_filter(z)
            first=campo.pass_filter(campo.select_lineup(z,self.l,'Solo titolari'))
            before=campo.pass_filter(campo.select_lineup(z,self.l,'Fino al primo cambio'))
            self.assertTrue(set(campo.involvement(first).index)<=starters)
            self.assertTrue(set(campo.involvement(all_pass).index)-starters)
            first_change=z[z.type_id.isin([18,19])].index[0]
            self.assertEqual(list(before.index),list(all_pass[all_pass.index<first_change].index))
            after=z[z.index>first_change]
            self.assertTrue(campo.select_lineup(after,self.l,'Fino al primo cambio').empty)
            self.assertGreater(len(first),len(before))

    def test_race(self):
        for multi in (True,False):
            mid=self.t[self.t.xg_penalty.gt(2) if multi else self.t.groupby('match_id').xg_penalty.transform('sum').eq(0)].match_id.iloc[0]
            g=self.t[self.t.match_id.eq(mid)]
            d=campo.read_field('2026-2027',[mid],self.l)
            html=campo.races(d,list(zip(g.team_id,g.team)))
            full,rest=html.split('npxG race')
            non_pen=rest.split('xT+ race')[0]
            for r in g.itertuples():
                self.assertIn(f'{r.team} · {report.fmt(r.xg)}',full)
                self.assertIn(f'{r.team} · {report.fmt(r.xg_npxg)}',non_pen)
            self.assertEqual(full.count('<circle ')-non_pen.count('<circle '),int(d.penalty.sum()))

    def test_tocchi(self):
        frame=pd.DataFrame(dict(type_id=[1,3,7,10,16,19,44,44,4,50,61,1,1],
                                outcome=[1,0,1,1,1,1,0,1,0,1,0,1,0],
                                x=[0,5,10,15,20,25,30,35,40,45,50,101,None],y=100))
        self.assertEqual(list(campo.touch_events(frame).index),[0,1,2,3,4,7,9,10])
        l=player_window(self.t,self.l,5)
        p=players(l)
        ids=[p[p.role.eq('Portieri')==keeper].index[0] for keeper in (False,True)]
        panels=campo.touch_panels('2026-2027',l,p,ids)
        for pid,html in zip(ids,panels,strict=True):
            matches=l.loc[l.player_id.eq(pid),'match_id']
            d=campo.read_field('2026-2027',matches,self.l)
            count=len(campo.touch_events(d[d.player_id.eq(pid)]))
            self.assertIn(f'{report.fmt(count,0)} azioni sul pallone',html)
            self.assertIn('filter:blur',html)
            self.assertIn(report.e(p.at[pid,'name']),html)

    def test_due_colonne(self):
        for view in campo.VIEWS[1:]:
            html=paired_maps(self.sides,self.l,view,[{},{}])
            self.assertNotIn('__heat_',html)
            self.assertEqual(html.count('class="club-tag"'),2*html.count('class="match-label"'))
            for _,name,_ in self.sides:self.assertIn(name,html)
            if view=='Tiri e porta':
                for _,name,_ in self.sides:self.assertIn(name,html.split('class="shot-detail"')[1].split('</g>')[0])
                self.assertIn('′',html)
            if view=='Passaggi':
                nodes=re.findall(r'<g class="pass-node"><title>.*? · (\d+) coinvolgimenti.*?</title><circle [^>]+? r="([\d.]+)"',html)
                values=sorted([(int(n),float(r)) for n,r in nodes])
                self.assertGreater(len(values),8)
                for (n,r),(m,v) in zip(values,values[1:]):
                    self.assertTrue(v>r if m>n else v==r)
        empty=[(i,name,z.iloc[:0]) for i,name,z in self.sides]
        for view in campo.VIEWS[1:]:
            self.assertIn('Nessun evento',paired_maps(empty,self.l,view,[{},{}]))

    def test_famiglie(self):
        for keeper in (False,True):
            keys=sum(report.profile_groups(keeper).values(),[])
            self.assertEqual(len(keys),len(set(keys)))
            self.assertEqual(set(keys),set(LABELS) if keeper else set(LABELS)-set(GK))
        p=players(self.l)
        pc,n=percentiles(p,450,ROLE)
        for keeper in (False,True):
            i=p[p.role.eq('Portieri')==keeper].index[0]
            html=report.profile(p,pc,i,n[i],ROLE,450,'Per 90 minuti')
            self.assertEqual(html.count('class="metric-row"'),len(LABELS) if keeper else len(LABELS)-len(GK))

    def test_grafico(self):
        p=players(self.l)
        q=p[(p.minutes>=450)&p.role.eq('Portieri')]
        pc,_=percentiles(q,0,ROLE)
        keys=['prevented','saves','save_pct']
        fig=distribution_figure(pc[keys],q.name,q.index[0],q[keys],'Percentile')
        self.assertEqual(len(fig.data),4)
        self.assertEqual(len(fig.layout.shapes),3)
        self.assertEqual(fig.data[-1].mode,'lines+markers')
