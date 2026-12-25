from streamlit.testing.v1 import AppTest
app = AppTest.from_file('app.py',default_timeout=45).run()
def check():
    if app.exception:
        raise RuntimeError([i.message for i in app.exception])
    print(app.radio[0].value, [b.label for b in app.selectbox],len(app.markdown),flush=True)
check()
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
    if page=='Squadre':
        app.selectbox[1].select_index(4).run()
        check()
app.selectbox[0].set_value('2021-2022').run()
app.radio[0].set_value('Giocatori').run()
check()
