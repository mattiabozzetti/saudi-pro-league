import unittest
import json
import numpy as np
import pandas as pd
from analytics import DATA,keeper_values,players,percentiles,ROLE,seasons
from indicatori import LABELS,DESCRIPTION,RATES,GK
from interattivo import render
from campo import read_field,races

class TestCampo(unittest.TestCase):
    def test_tutte_stagioni(self):
        for season in seasons():
            with self.subTest(season=season):
                path=DATA/season
                t=pd.read_parquet(path/'squadre.parquet')
                l=pd.read_parquet(path/'giocatori.parquet')
                d=pd.read_parquet(path/'campo.parquet',columns=['match_id','team_id','shot','penalty','own','sot','prog','outcome','xg','psxg','xt','vaep','xa','buildup','block_xg','keeper','cx','gy','gz','event_id'])
                self.assertEqual(set(d.match_id),set(t.match_id))
                self.assertEqual(t.shots.sum(),(d.shot&~d.own).sum())
                self.assertTrue(d[d.psxg.notna()][['gy','gz']].notna().all().all())
                self.assertFalse(d.duplicated(['match_id','event_id']).any())
                self.assertTrue(t.xp.between(0,3.00001).all())
                self.assertTrue(t.groupby('match_id').xp.sum().between(1.99999,3.00001).all())
                grouped=d.assign(prog_ok=d.prog&d.outcome.eq(1),xt_positive=d.xt.clip(lower=0),carries=d.cx.notna()).groupby(['match_id','team_id'])
                tt=t.set_index(['match_id','team_id']).sort_index()
                for key in ['xg','psxg','vaep','xa','buildup','xt_positive','carries','prog_ok','block_xg']:
                    np.testing.assert_allclose(grouped[key].sum().sort_index(),tt[key],atol=2e-6,rtol=1e-5)
                g=keeper_values(l[l.role=='Portieri'])
                np_shots=d[d.shot&~d.penalty]
                np.testing.assert_allclose(np_shots.groupby(['match_id','team_id']).xg.sum().reindex(tt.index,fill_value=0),tt.xg_npxg,atol=2e-6)
                keepers=g.set_index(['match_id','player_id']).faced_npxg
                by_keeper=np_shots.groupby(['match_id','keeper']).xg.sum()
                np.testing.assert_allclose(by_keeper.reindex(keepers.index,fill_value=0),keepers,atol=2e-6)
                self.assertEqual(g.faced.sum(),(d.sot&d.keeper.notna()).sum())
                self.assertEqual(g.eligible.sum(),(d.psxg.notna()&d.keeper.notna()).sum())
                np.testing.assert_allclose(g.prevented,g.faced_ps-g.ps_goals,atol=1e-9)
                self.assertTrue((g.saves<=g.faced).all())
                p,q=players(l,True),players(l,False)
                self.assertTrue(set(LABELS)==set(DESCRIPTION))
                self.assertTrue(set(LABELS).issubset(p.columns))
                np.testing.assert_allclose(p[list(RATES)],q[list(RATES)],equal_nan=True)
                self.assertTrue(p.loc[p.role.ne('Portieri'),GK].isna().all().all())
                pc,n=percentiles(p,450,ROLE)
                self.assertTrue(((pc>=0)&(pc<=100)|pc.isna()).all().all())
                self.assertFalse(np.isinf(p[list(LABELS)]).any().any())

    def test_interattivo(self):
        for season in ['2013-2014','2026-2027']:
            t=pd.read_parquet(DATA/season/'squadre.parquet')
            l=pd.read_parquet(DATA/season/'giocatori.parquet')
            club=t.iloc[-1]
            html=render(season,club.team,[club.match_id])
            payload,_=json.JSONDecoder().raw_decode(html.split('const DATA=',1)[1])
            self.assertEqual(len(payload['matches']),1)
            self.assertIn("$('match').value='0'",html)
            events=payload['matches'][0]['events']
            self.assertAlmostEqual(sum(e['xg'] or 0 for e in events if e['team']==club.team_id),club.xg,places=5)
            self.assertAlmostEqual(sum(e['vaep'] or 0 for e in events if e['team']==club.team_id),club.vaep,places=5)
            match=t[t.match_id.eq(club.match_id)]
            d=read_field(season,[club.match_id],l)
            self.assertEqual(len(events),len(d))
            result=races(d,list(zip(match.team_id,match.team)))
            self.assertNotIn('nan',result.lower())
