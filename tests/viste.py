from streamlit.testing.v1 import AppTest
app=AppTest.from_file('app.py',default_timeout=45).run()
def check():
    if app.exception:raise RuntimeError([i.message for i in app.exception])
def choose(label,value):
    next(i for i in app.selectbox if i.label==label).set_value(value).run()
    check()
for page,label in [('Squadre','Analisi'),('Partite','Analisi partita'),('Giocatori','Analisi giocatore'),('Portieri','Analisi giocatore'),('Metriche',None)]:
    app.radio[0].set_value(page).run()
    check()
    if not label: continue
    if page in ('Giocatori','Portieri'):
        pid=next(i.value for i in app.selectbox if i.label=='Giocatore')
        for window in ('Ultima presenza','Ultime 3','Ultime 10','Ultime 5'):
            choose('Finestra nel periodo',window)
            assert next(i.value for i in app.selectbox if i.label=='Giocatore')==pid
        assert any('5 presenze' in item.value for item in app.caption)
    if page=='Partite':
        assert any('npxG race' in m.value for m in app.markdown)
    for v in next(i for i in app.selectbox if i.label==label).options:
        print(page,v,flush=True)
        choose(label,v)
        if v=='Passaggi':
            for mode in ('Solo titolari','Fino al primo cambio','Con sostituzioni'):
                choose('Giocatori in passmap',mode)
            choose('Tipo di passaggio','Progressivi')
            choose('Frazione','Primo tempo')
            app.slider[0].set_range(7,22).run()
            check()
            if page=='Partite':
                assert not any(i.label=='Squadra osservata' for i in app.selectbox)
                assert any('paired' in m.value for m in app.markdown)
        if page=='Squadre' and v=='Piazzati':
            choose('Prospettiva','Avversari')
print('OK')
