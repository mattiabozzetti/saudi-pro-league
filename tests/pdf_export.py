"""Verifica end-to-end degli export. Richiede Chrome o Chromium."""
from streamlit.testing.v1 import AppTest

app = AppTest.from_file('app.py', default_timeout=100).run()


def verify():
    assert not app.exception
    next(b for b in app.button if b.label == 'Prepara PDF').click().run()
    assert not app.error and not app.exception
    key, data = app.session_state['pdf_export']
    assert data.startswith(b'%PDF-') and data.rstrip().endswith(b'%%EOF')
    assert any(b.key == 'make_' + key for b in app.button)
    assert any(b.label == 'Scarica PDF' for b in app.get('download_button'))


for view in ['Giocatori', 'Portieri', 'Ranking']:
    app.radio[0].set_value(view).run()
    verify()
app.selectbox(key='lead_n').set_value(20).run()
verify()
app.radio(key='ranking_view').set_value('Confronto giocatori').run()
verify()

app.radio[0].set_value('Partite').run()
app.selectbox(key='match_view').set_value('Passaggi').run()
app.selectbox(key='matchhalf').set_value('Primo tempo').run()
verify()
app.radio[0].set_value('Squadre').run()
app.selectbox(key='club_window').set_value('Ultime 3').run()
app.checkbox(key='appendix_Squadre').uncheck().run()
verify()
