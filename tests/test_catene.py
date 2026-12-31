import unittest
import pandas as pd
from catene import enrich, KEY
from piazzati import distribution


class Catene(unittest.TestCase):
    def test_credito_unico_e_finestre(self):
        def event(t, pid, kind, value=0, context='', dead=''):
            return dict(match_id=1,period_id=1,team_id=1,player_id=pid,minute=0,second=t,
                        type_id=kind,outcome=1,dead=dead,shot=kind==13,own=False,context=context,
                        xg=value if kind==13 else 0,xplus=value if kind==1 else 0)
        field=pd.DataFrame([event(0,1,49),event(2,1,1,.1),event(6,2,1,.2),event(12,1,13,.4),
                            event(13,2,13,.1),event(25,2,1,dead='Punizione'),event(26,3,1),
                            event(27,4,13,.2,'indirect_fk')])
        out=enrich(field[KEY].drop_duplicates(),field).set_index('player_id')
        self.assertAlmostEqual(out.at[1,'xg_chain'],.5)
        self.assertAlmostEqual(out.at[1,'xt_chain_fast'],.3)
        self.assertAlmostEqual(out.at[2,'xg_chain_fast'],.4)
        self.assertAlmostEqual(out.at[4,'xg_fk_second'],.2)
        self.assertEqual(out.at[3,'xg_chain_fast'],0)

    def test_campo(self):
        svg=distribution([{'zone':'Centro · area piccola'}]*3)
        self.assertIn('Centro · area piccola · 3',svg)
        self.assertIn('Palo sinistro · 0',svg)
        self.assertIn('<svg',svg)

    def test_corner_transizione_seconda_palla(self):
        from catene import six_inputs
        from analytics import team_six
        def event(t, pid, kind, value=0, dead='',team=1):
            return dict(match_id=1,period_id=1,team_id=team,player_id=pid,minute=0,second=t,
                        type_id=kind,outcome=1,dead=dead,shot=kind==13,own=False,context='',
                        xg=value if kind==13 else 0,xplus=value if kind==1 else 0,end_x=93,end_y=50)
        field=pd.DataFrame([event(0,1,1,dead='Corner'),event(2,2,13,.4),
                            event(7,3,12,team=2),event(10,1,49),event(14,2,13,.2),
                            event(20,1,1,dead='Corner'),event(21,3,12,team=2),
                            event(27,1,49),event(30,2,13,.1)])
        people=field[field.team_id==1][KEY].drop_duplicates().assign(corners=[2,0],buildup=0,recv_xt=0)
        out=six_inputs(people,field)
        totals=team_six(out)
        self.assertAlmostEqual(totals.corner100,20,places=4)
        self.assertEqual(totals.first_pct,50)
        self.assertEqual(totals.break_pct,100)
        self.assertEqual(totals.breaks_team,2)
        self.assertAlmostEqual(totals.second_xg,.2)
