"""Distribuzioni a punti adattate da MATAnalysis, con i valori e i ruoli della Saudi League."""
import textwrap
import pdf_report
from report import title as heading, table

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics import ALL, ROLE, players, percentiles
from indicatori import FAMILIES, LABELS, GK, RATES
from report import e, fmt, kpis, wrap, grid, panel, leaders


def distribution_figure(scores,names,selected,raw,scale):
    fig=go.Figure()
    native=scale=='Valori per metrica'
    zscore=scale=='Z-score'
    titles=[]
    for i,(name,col) in enumerate(scores.items()):
        titles.append('<br>'.join(textwrap.wrap(name,19)))
        values=col.dropna().sort_values()
        if values.empty:continue
        width=((values.max()-values.min())/40 or 1) if native else (.1 if zscore else 2.5)
        buckets=values.groupby((values/width).round())
        counts=buckets.transform('size')
        offset=(buckets.cumcount()-(counts-1)/2)*min(.038,.56/counts.max())
        ranks=raw[name].rank(method='min',ascending=False)
        def tip(pid):
            detail=f'{e(names.loc[pid])}<br>{e(name)} · {fmt(raw.at[pid,name])}'
            if not native:detail+=f'<br>{scale} · {fmt(col.loc[pid],2 if zscore else 1)}'
            return detail+f'<br>{int(ranks.loc[pid])}° su {raw[name].count()}'
        fig.add_scatter(x=i+offset,y=values,mode='markers',marker=dict(size=6,color='#8197a6',opacity=.5),
                        text=[tip(pid) for pid in values.index],hovertemplate='%{text}<extra></extra>')
        mean=values.mean()
        fig.add_shape(type='line',x0=i-.43,x1=i+.43,y0=mean,y1=mean,
                      line=dict(color='#758994',width=1,dash='dot'),layer='below')
        fig.add_annotation(x=i-.43,y=mean,text='Media '+fmt(mean,2 if native or zscore else 1),showarrow=False,
                           xanchor='left',yanchor='bottom',bgcolor='rgba(255,255,255,.92)',font=dict(size=10))
        v=col.loc[selected]
        if pd.notna(v):
            fig.add_annotation(x=i,y=v,xshift=9,showarrow=False,xanchor='left',align='left',
                text=f'<b>{fmt(v,2 if native or zscore else 1)}</b><br>{int(ranks.at[selected])}° su {len(values)}',
                bgcolor='rgba(255,255,255,.93)',font=dict(color='#154866',size=11))
    fig.add_scatter(x=list(range(len(scores.columns))),y=scores.loc[selected],mode='lines+markers',
                    connectgaps=False,line=dict(color='#2185b2',width=1.5),
                    marker=dict(size=14,color='#2185b2',line=dict(width=2,color='white')),
                    text=[f'{e(names.loc[selected])}<br>{e(k)} · {fmt(raw.at[selected,k])}<br>{scale} · {fmt(scores.at[selected,k])}' for k in scores],
                    hovertemplate='%{text}<extra></extra>')
    fig.update_layout(showlegend=False,height=350 if native else 430,margin=dict(l=12,r=16,t=24,b=56),
                      template='plotly_white',plot_bgcolor='white',paper_bgcolor='white',
                      font=dict(color='#334d5e',family='Roboto, Arial, sans-serif',size=12),
                      hoverlabel=dict(bgcolor='white',font_color='#1d3545'),hovermode='closest')
    fig.update_yaxes(fixedrange=True,gridcolor='#e3edf2',zerolinecolor='#a1b4bd',automargin=True,nticks=7)
    if not zscore and not native:
        fig.update_yaxes(range=[-7,107],tickvals=list(range(0,101,20)))
    if zscore:fig.update_yaxes(title='Deviazioni standard',rangemode='tozero')
    fig.update_xaxes(range=[-.5,len(scores.columns)-.5],fixedrange=True,showgrid=False,
                     zeroline=False,tickvals=list(range(len(scores.columns))),ticktext=titles,automargin=True)
    return fig


def leader_view(l,season,start,end):
    a,b,c,d=st.columns([1.25,1.3,1,1])
    role=a.selectbox('Ruolo',['Tutti',*sorted(l.role.unique())],key='lead_role')
    unit=b.selectbox('Valori',['Totali','Per 90 minuti'],key='lead_unit')
    per90=unit=='Per 90 minuti'
    p=players(l,per90)
    if role!='Tutti':
        p=p[p.role.eq(role)]
    if p.empty:
        st.info('Nessuna presenza con questo ruolo nel periodo.')
        return
    maximum=int(p.minutes.max())
    minimum=c.number_input('Minuti minimi',0,maximum,min(450,maximum//90*30) if per90 else 0,
                           step=30,key='lead_minutes_'+unit)
    limit=d.selectbox('Primi giocatori',[5,10,20],key='lead_n')
    q=p[p.minutes.ge(minimum)]
    if q.empty:
        st.info('Nessun giocatore supera la soglia selezionata.')
        return
    standard=['goals','assists','xg','xg_npxg','vaep','xt_positive','xa','xt_net']
    if role=='Portieri':
        standard=['saves','save_pct','prevented','clean_sheet','faced_xg','faced_npxg','faced_ps','claims']
    options=[k for k in LABELS if k not in GK or role in ('Portieri','Tutti')]
    chosen=st.multiselect('Metriche dei leader',options,default=standard,format_func=LABELS.get,
                          key='lead_metrics_'+str(role=='Portieri'))
    if not chosen:
        st.info('Scegli una o più metriche per vedere i leader.')
        return
    note=f'{unit} · {len(q)} giocatori · inclusi i pari merito all’ultimo posto.'
    if 'assists' in chosen:
        note+=' Gli assist sono stimati sui passaggi chiave seguiti da gol su azione o in contropiede.'
    st.caption(note)
    cards=[]
    for k in chosen:
        title='Leader per '+LABELS[k]
        cards.append(panel(title,'Rapporto' if k in RATES else unit,leaders(q,k,limit,per90)))
    st.markdown(wrap(grid(*cards)),unsafe_allow_html=True)
    caption=f'{season} · {start} – {end} · {role} · minimo {minimum} minuti'
    pdf_report.button('Ranking · Leader',caption,heading(f'Primi {limit} per metrica',note,'Ranking')+grid(*cards),f'Leader_{season}_{end}')


def ranking(l,season,start,end):
    view=st.radio('Analisi ranking',['Leader','Confronto giocatori'],horizontal=True,
                  label_visibility='collapsed',key='ranking_view')
    if view=='Leader':
        return leader_view(l,season,start,end)
    a,b,c,d=st.columns([1.3,1.3,1.25,1])
    role=a.selectbox('Ruolo',['Tutti',*sorted(l.role.unique())],key='rank_role')
    club=b.selectbox('Club in evidenza',['Tutte',*sorted(l.team.unique())],key='rank_team')
    unit=c.selectbox('Valori',['Per 90 minuti','Totali'],key='rank_unit')
    maximum=int(l.groupby('player_id').minutes_played.sum().max())
    minimum=d.number_input('Minuti minimi',0,maximum,min(450,maximum//90*30),30,key='rank_min')
    p=players(l,unit=='Per 90 minuti')
    q=p[p.minutes.ge(minimum)]
    if role!='Tutti':q=q[q.role.eq(role)]
    choices=q if club=='Tutte' else q[q.index.isin(l.loc[l.team.eq(club),'player_id'])]
    if choices.empty:
        st.info('Nessun giocatore con questi filtri. Riduci la soglia minuti o cambia club.')
        return
    names=q['name'].astype(str)+' · '+q.team.astype(str)
    a,b=st.columns([1.2,1.8])
    selected=a.selectbox('Giocatore in evidenza',names.loc[choices.index].sort_values().index.tolist(),format_func=names.get,key='rank_player')
    mode=b.radio('Confronta',['Metriche singole','Famiglie','Scelta libera'],horizontal=True,key='rank_mode')
    st.caption(f'{len(q)} giocatori · {role} · {unit} · almeno {minimum} minuti. Il club restringe la scelta del giocatore in evidenza. La distribuzione include tutti i club.')
    pc,_=percentiles(q,0,ALL)
    by_family=mode=='Famiglie'
    families={name:keys for name,keys in FAMILIES.items() if name!='Portieri' or role=='Portieri'}
    if role=='Portieri':
        families={'Portieri':GK,**families}
    if by_family:
        raw=pd.DataFrame({name:pc[keys].mean(axis=1) for name,keys in families.items()})
        raw=raw.dropna(axis=1,how='all')
        pct=raw
        st.caption('Ogni famiglia mostra la media dei percentili disponibili. Un valore elevato indica maggiore volume anche per falli e perdite.')
    else:
        if mode=='Metriche singole':
            family=st.selectbox('Famiglia di metriche',list(families))
            keys=families[family]
        else:
            keys=sorted([k for group in families.values() for k in group],key=LABELS.get)
        raw=q[keys].rename(columns=LABELS).dropna(axis=1,how='all')
        pct=pc[keys].rename(columns=LABELS)
    if not len(raw.columns):
        st.info('Campione insufficiente per questa selezione. Prova con più gare o meno minuti minimi.')
        return
    a,b=st.columns([2.4,1])
    defaults=[k for k in raw if pd.notna(pct.at[selected,k])][:4] or list(raw)[:4]
    chosen=a.multiselect('Dimensioni del grafico',list(raw),default=defaults,max_selections=5)
    scale=b.selectbox('Scala',['Punteggio','Z-score'] if by_family else ['Percentile','Z-score','Valori per metrica'])
    if not chosen:
        st.info('Seleziona fino a cinque dimensioni.')
        return
    raw=raw[chosen]
    if scale=='Z-score':
        sd=raw.std(ddof=0)
        scores=(raw-raw.mean()).div(sd.where(sd>1e-12))
    elif scale=='Valori per metrica':
        scores=raw
    else:
        scores=pct[chosen]
    skipped=scores.columns[scores.isna().all()].tolist()
    if skipped:st.caption('Scala non disponibile per distribuzione costante o campione ridotto · '+', '.join(skipped))
    scores=scores.dropna(axis=1,how='all')
    config={'displayModeBar':False,'responsive':True}
    plots=[]
    def chart(frame):
        fig=distribution_figure(frame,names,selected,raw,scale)
        plots.append(fig.to_json())
        return fig
    if len(scores.columns):
        if scale=='Valori per metrica':
            cols=st.columns(2 if len(scores.columns)==4 else min(3,len(scores.columns)))
            for i,k in enumerate(scores):
                cols[i%len(cols)].plotly_chart(chart(scores[[k]]),
                    theme=None,width='stretch',config=config,key=f'rank_native_{i}')
        else:
            st.plotly_chart(chart(scores),theme=None,width='stretch',config=config,key='rank_dist')
        st.caption('Un punto per giocatore. La linea tratteggiata indica la media. La posizione ordina i valori dal più alto al più basso.')
        values=[]
        for k in scores:
            number=raw.at[selected,k]
            rank=raw[k].rank(ascending=False,method='min').at[selected]
            values.append((k,fmt(number),f'{int(rank)}° su {raw[k].count()}' if pd.notna(rank) else 'Dato assente'))
        st.markdown(wrap(kpis(values)),unsafe_allow_html=True)
    out=pd.concat([q[['name','team','role','games','minutes']],q[list(LABELS)].rename(columns=LABELS),pc.rename(columns=LABELS).add_prefix('P ')],axis=1)
    out.index.name='player_id'
    out=out.rename(columns={'name':'Nome','team':'Club','role':'Ruolo','games':'Gare','minutes':'Minuti'})
    out=out.assign(Stagione=season,Dal=start,Al=end,Unità=unit,Soglia=minimum,Campione=len(q))
    st.download_button('Esporta valori e percentili CSV',out.to_csv(sep=';',decimal=',',float_format='%.6f').encode('utf-8-sig'),
                       f'Ranking_{season}_{end}.csv','text/csv',on_click='ignore')

    if plots:
        caption=f'{season} · {start} – {end} · {role} · {unit} · minimo {minimum} minuti · {len(q)} giocatori'
        graph='<div class="plot"></div>'
        body=heading(names.loc[selected],scale+' · '+mode,'Ranking · Confronto giocatori')+kpis(values)
        body+=grid(*([graph]*len(plots))) if len(plots)>1 else graph
        body+='<div class="note">Ogni punto rappresenta un giocatore. La linea tratteggiata indica la media. Posizioni in ordine decrescente.</div>'
        if by_family:
            body+='<div class="note">Le famiglie sono medie dei percentili disponibili.</div>'
        if skipped:
            body+='<div class="note">Scala non disponibile · '+e(', '.join(skipped))+'</div>'
        # Archivio compatto dei valori sottostanti a ogni punto del grafico.
        ranks=raw.rank(ascending=False,method='min')
        rows=[]
        for i in names.sort_values().index:
            row=[e(names[i])]
            for k in chosen:
                rank=ranks.at[i,k]
                row.append(f'{fmt(raw.at[i,k])} · {fmt(scores.at[i,k]) if k in scores else "—"} · {int(rank)}°' if pd.notna(rank) else '—')
            rows.append(row)
        body+='<div class="appendix">'+heading('Dati del confronto',f'Valore · {scale} · posizione','Ranking')+table(['Giocatore e club',*map(e,chosen)],rows)+'</div>'
        pdf_report.button('Ranking · '+names.loc[selected],caption,body,f'Ranking_{season}_{end}',plots)
