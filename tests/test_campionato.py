import unittest
import pandas as pd
from analytics import DATA, TEAM_LABELS, SUMMARY, club_metrics, players
from report import club_strip, comparison_rows, league, league_comparison, leaders, fmt


class Campionato(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base=DATA/'2026-2027'
        cls.t=pd.read_parquet(base/'squadre.parquet')
        cls.l=pd.read_parquet(base/'giocatori.parquet')
        cls.means,cls.groups=club_metrics(cls.t,cls.l)

    def test_sintesi(self):
        self.assertEqual(self.groups['Sintesi'],list(SUMMARY))
        self.assertEqual(len(SUMMARY),18)
        self.assertTrue(set(TEAM_LABELS).issubset(self.means))
        self.assertNotIn('Leader per',league(self.t,players(self.l,False)))
        html=league_comparison(self.means,self.groups,'Abha FC')
        self.assertEqual(html.count('class="club-dot ')+html.count('class="club-dot"'),18*18)
        self.assertEqual(html.count('club-dot chosen'),18)
        self.assertIn('aria-label="Abha FC · 0,31"',html)
        self.assertIn('aria-label="Abha FC · 1,02"',html)
        all_html=league_comparison(self.means,self.groups,'Abha FC','Tutte le metriche')
        self.assertEqual(all_html.count('class="club-track"'),len(self.means.columns))

    def test_parate(self):
        keepers=self.l[self.l.role.eq('Portieri')]
        games=keepers.groupby(['team','match_id'])[['saves','faced']].sum()
        rates=100*games.saves/games.faced.where(games.faced>0)
        pd.testing.assert_series_equal(self.means.save_pct,rates.groupby('team').mean(),check_names=False)
        self.assertTrue(self.means.save_pct.between(0,100).all())

    def test_periodo(self):
        matches=self.t[self.t.date.eq(self.t.date.max())]
        means,_=club_metrics(matches,self.l[self.l.match_id.isin(matches.match_id)])
        self.assertEqual(set(means.index),set(matches.team))
        for team in means.index:
            a=matches[matches.team.eq(team)]
            self.assertAlmostEqual(means.at[team,'xg'],a.xg.mean())
            self.assertAlmostEqual(means.at[team,'npxga'],matches.loc[matches.opp.eq(team),'xg_npxg'].mean())

    def test_valori_uguali_e_mancanti(self):
        v=pd.Series({'A & B':1.,'C':1.,'D':None})
        html=club_strip(v,'C')
        self.assertEqual(html.count('left:50.000%'),2)
        self.assertIn('A &amp; B',html)
        self.assertIn('club-dot chosen',html)
        self.assertNotIn('nan',html)
        self.assertNotIn('D ·',html)
        rows=comparison_rows(v.to_frame('xg'),['xg'],'D')
        self.assertIn('<td class="points">—</td>',rows)
        self.assertIn('<td>1,00</td>',rows)

    def test_leader(self):
        p=players(self.l,False)
        for key in ['goals','assists','xg','xg_npxg','vaep','xt_positive','xt_net','xa']:
            html=leaders(p,key,5)
            self.assertIn(p.at[p[key].idxmax(),'name'],html)
            self.assertEqual(html.count('class="leader-row"'),len(p.nlargest(5,key,keep='all')))
