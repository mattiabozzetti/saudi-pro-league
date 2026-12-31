import unittest
import pandas as pd
from piazzati import annotate, zone, analysis


class Piazzati(unittest.TestCase):
    def test_sides(self):
        for y in (1,99):
            self.assertEqual(zone(y,93,50),'Centro porta')
            self.assertEqual(zone(y,80,50),'Fuori area')
        self.assertEqual(zone(99,93,60),zone(1,93,40))
        self.assertEqual(zone(1,93,60),'Secondo palo')
        self.assertEqual(zone(99,93,67),'Prima del palo')

    def test_sequences(self):
        def event(t,player,kind,team=1):
            return dict(match_id=1,period_id=1,team_id=team,minute=0,second=t,
                        type_id=13 if kind=='shot' else 1,player_id=player,player_name=str(player),
                        dead='Corner' if kind=='start' else '',shot=kind=='shot',own=False,
                        context='',xg=.25,outcome=1,x=95,y=50,end_x=95,end_y=50,fixture='A-B')
        d=annotate(pd.DataFrame([event(0,1,'start'),event(2,2,'shot'),event(4,1,'start'),
             event(6,2,'pass'),event(7,3,'shot'),event(8,1,'start'),event(9,4,'pass',2),
             event(10,3,'shot'),event(11,1,'start'),event(45,2,'shot')]))
        a=d[d.piece.notna()]
        self.assertEqual([len(p['shots']) for p in a.piece],[1,1,0,0])
        self.assertEqual([p['touches'] for p in a.piece],[0,1,0,0])
        self.assertEqual(a.piece.iloc[1]['shots'][0][1],'2')
        self.assertIn('0,50 xA',analysis(a)[0])
