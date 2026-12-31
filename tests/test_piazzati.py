import unittest
import pandas as pd
from piazzati import annotate, zone, analysis


class Piazzati(unittest.TestCase):
    def test_sides(self):
        for y in (1,99):
            self.assertEqual(zone(y,93,50),'Centro · dietro')
            self.assertEqual(zone(y,96,50),'Centro · area piccola')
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
        self.assertEqual(a.piece.iloc[1]['shooters'], {3})
        self.assertNotIn(2,a.piece.iloc[1]['shooters'])
        html=analysis(a.assign(ok=True,xt=0,y=[99,1,1,1]),split="Corner")[1]
        self.assertEqual(html.count('aria-label="Campo da sinistra a destra"'),4)
        self.assertEqual(html.count('Sinistra · 1 battuta ·'),2)
        self.assertEqual(html.count('Destra · 3 battute ·'),2)
        self.assertEqual(html.count('class="piece-tip"'),4)
        self.assertEqual(html.count('class="viz corner-half"'),2)
        self.assertNotIn('corner-rate',html)
        self.assertIn('Con tiro <b>1</b> <small>33,3%</small>',html)
        self.assertIn('scope="colgroup"',html)
        self.assertEqual(html.count('class="pitch-lines"'),6)
        from campo import deadballs
        for piece in a.piece:
            piece['kind']='Rimessa'
        throw=deadballs(a.assign(ok=True,xt=0,y=[99,1,1,1],end_x=[42,80,95,96]))
        self.assertIn('Rimesse da sinistra',throw)
        self.assertIn('Rimesse da destra',throw)
        self.assertIn('Metà difensiva · 1',throw)
        self.assertNotIn('Primo arrivo',throw)
        self.assertEqual(throw.count('class="viz corner-half"'),2)
        self.assertEqual(throw.count('class="zone-detail"'),3)
        self.assertEqual(throw.count('class="piece-tip"'),4)

    def test_arrivi(self):
        from piazzati import arrival_cell,CELLS
        for i,(l,r,t,b) in enumerate(CELLS):
            self.assertEqual(arrival_cell(100-(t+b)/2.1,100-(l+r)/1.36),i)
        self.assertIsNone(arrival_cell(49,50))

    def test_arrow_detail(self):
        from campo import arrows
        d=pd.DataFrame([dict(x=100,y=0,end_x=95,end_y=50,ok=True,xt=.01,
             player_name='Rossi',minute=32,second=5,fixture='A – B',match_id=1,
             piece={'shots':[('Test',None,.23,3)],'zone':'Centro · area piccola'})])
        html=arrows(d,complete=True)
        self.assertIn('Rossi · 32′05 · 0,230 xG · A – B',html)
        self.assertIn('class="piece-tip"',html)
        self.assertIn('viewBox="0 0 560 407"',html)

    def test_free_kick_lanes(self):
        from piazzati import split_balls, side_fields
        a=pd.DataFrame(dict(y=[0,100/3,50,200/3,100],x=60,end_x=92,end_y=47,
                            piece=[dict(shots=[],goal=False,touches=0,physical='Secondo palo',zone='Primo palo')]*5,
                            minute=10,second=5,match_id=1,ok=True,xt=.01,fixture='A-B',player_name='Rossi'))
        parts=split_balls(a,'Punizione')
        self.assertEqual([list(g.index) for _,g in parts],[[4],[1,2,3],[0]])
        html=side_fields(a,'Punizione')
        self.assertEqual(html.count('aria-label="Campo da sinistra a destra"'),6)
        self.assertEqual(html.count('class="piece-tip"'),5)
        self.assertEqual(html.count('Centro · 3 battute ·'),2)
        self.assertIn('Direzione di gioco',html)
        self.assertEqual(html.count('class="viz corner-half"'),3)
        self.assertEqual(html.count('class="zone-detail"'),4)

    def test_second_touch(self):
        from piazzati import production
        first=('A','B',.25,2)
        rebound=('A',None,.5,3)
        plays=[dict(shots=[first,rebound],goal=True,touches=1),
               dict(shots=[],goal=False,touches=2)]
        self.assertEqual(production(plays),(2,2,1,.75,.25,2,0,1,.25,.25,0))
