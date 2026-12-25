"""Pacchetto offline con classifica, report di club e percentili del periodo."""
import io
import re
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
from analytics import DATA, ROLE, LABELS, club_metrics, with_npxga, coverage, players, percentiles, standings
import report as ui
import campo


def club_zip(t,l,shots,season,minimum=450,field_path=None):
    t=with_npxga(t)
    p = players(l,False)
    period = f'{season} · {ui.date(t.date.min(),True)} – {ui.date(t.date.max(),True)}'
    note = f'Copertura VAEP individuale {coverage(t,l):.2%}.'
    out = io.BytesIO()
    with ZipFile(out,'w',compression=ZIP_DEFLATED) as z:
        def add(name,body):
            filename = re.sub(r'[^\w-]+','_',name)+'.html'
            z.writestr(filename,ui.doc(name,period+' · '+note,body))
        means,groups=club_metrics(t,l)
        add('Saudi Pro League',ui.league(t,p)+ui.league_comparison(means,groups,family='Tutte le metriche'))
        field=campo.read_field(season,t.match_id.unique(),l,field_path)
        for club in sorted(t.team.unique()):
            add(club,campo.complete(t,club,l,shots,field[field.match_id.isin(t[t.team.eq(club)].match_id)]))
        for name,df in [('Classifica',standings(t)),('Gare',t)]:
            z.writestr(name+'.csv',df.to_csv(index=False,sep=';',decimal=',',float_format='%.6f').encode('utf-8-sig'))
        group = players(l,True)
        pct,n = percentiles(group,minimum,ROLE)
        frame = group.join(pct.add_prefix('P_')).assign(campione=n,soglia=minimum,stagione=season)
        frame = frame.rename(columns={**LABELS,**{'P_'+k:'P '+v for k,v in LABELS.items()}})
        z.writestr('Giocatori_per90_pari_ruolo.csv',frame.to_csv(sep=';',decimal=',',float_format='%.6f').encode('utf-8-sig'))
    return out.getvalue()


if __name__=='__main__':
    from analytics import seasons,ROOT
    import sys
    s = sys.argv[1] if len(sys.argv)>1 else seasons()[0]
    dest = ROOT/'report_generati'
    dest.mkdir(exist_ok=True)
    data = [pd.read_parquet(DATA/s/(k+'.parquet')) for k in ('squadre','giocatori','azioni')]
    out = dest/f'Saudi_Pro_League_{s}_{data[0].date.max()}.zip'
    out.write_bytes(club_zip(*data,s))
    print(out)
