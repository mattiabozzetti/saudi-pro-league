from streamlit.testing.v1 import AppTest
app = AppTest.from_file('app.py',default_timeout=45).run()
def check():
    if app.exception:
        raise RuntimeError([i.message for i in app.exception])
    print(app.radio[0].value, [b.label for b in app.selectbox],len(app.markdown),flush=True)
check()
assert not any('Leader per' in m.value for m in app.markdown)
app.selectbox(key='league_highlight').set_value('Al Hilal FC').run()
assert any('Al Hilal FC · Medie per gara' in m.value and 'club-dot chosen' in m.value for m in app.markdown)
app.selectbox(key='league_family').set_value('Tutte le metriche').run()
check()
assert any(m.value.count('class="club-track"')>=190 for m in app.markdown)
for page in ['Squadre','Partite','Giocatori','Ranking','Archivio']:
    app.radio[0].set_value(page).run()
    check()
    if page=='Giocatori':
        import pandas as pd
        from analytics import DATA,players
        p = players(pd.read_parquet(DATA/app.selectbox[0].value/'giocatori.parquet'))
        ids = p[p.role.eq(p.role.value_counts().index[0])].index[1:3]
        app.selectbox(key='primo').set_value(ids[0]).run()
        app.selectbox(key='secondo').set_value(ids[1]).run()
        check()
        next(i for i in app.selectbox if i.label=='Valori').set_value('Totali').run()
        check()
        assert [app.selectbox(key=i).value for i in ['primo','secondo']]==list(ids)
        next(i for i in app.selectbox if i.label=='Confronto').set_value('Tutta la lega').run()
        assert [app.selectbox(key=i).value for i in ['primo','secondo']]==list(ids)
        check()
    if page=='Ranking':
        assert any('Leader per Gol' in m.value and 'Leader per VAEP' in m.value for m in app.markdown)
        app.selectbox(key='lead_role').set_value('Portieri').run()
        check()
        assert any('Leader per Parate' in m.value for m in app.markdown)
        app.radio(key='ranking_view').set_value('Confronto giocatori').run()
        check()
        assert app.get('plotly_chart')
    if page=='Squadre':
        app.selectbox[1].select_index(4).run()
        check()
app.selectbox[0].set_value('2021-2022').run()
app.radio[0].set_value('Giocatori').run()
check()
