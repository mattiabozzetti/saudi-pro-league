"""Stampa locale, senza servizi esterni. Lo stesso HTML alimenta app e PDF."""
from pathlib import Path
import shutil
import json
import hashlib
from concurrent.futures import ThreadPoolExecutor
import streamlit as st
from report import doc, e

PRINT = """
body{margin:0;padding:0!important}
.spl{font-family:Arial,sans-serif;line-height:1.32}
.spl .mast,.spl>.section:last-child{display:none}
.spl>.section{margin:0 0 20px;border:0;background:#eff7fa;padding:12px 16px;font-size:14px}
.spl .grid,.spl .asym{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px}
.spl .profile-top{grid-template-columns:1.35fr 1fr}
.spl .panel{break-inside:avoid;margin:0 0 18px}
.spl .head{padding:9px 10px;background:#edf5f9;border-left:4px solid #147fac;break-after:avoid;margin-bottom:4px}
.spl .head b{color:#113954;font-weight:600;font-size:17px}
.spl .name{font-size:27px;font-weight:600}
.spl .identity,.spl .head,.spl .section{break-after:avoid}
.spl .identity,.spl .profile-top,.spl .kpis,.spl .leader-row,.spl .metric-row,.spl svg,.spl tr,.spl .plot,.spl .note{break-inside:avoid}
.spl .metric-row{min-height:29px;font-size:14px;gap:7px;padding:4px 0}
.spl .leader-row{padding:5px 0;grid-template-columns:23px 1.65fr 1fr 54px}
.spl .pname,.spl .leader-row .pname small,.spl .barline small{overflow:visible;white-space:normal;overflow-wrap:anywhere}
.spl .viz{max-height:510px}
.spl .scroll{overflow:visible}
.spl table{width:100%;white-space:normal}
.spl table :is(td,th){font-size:13px!important;padding:6px 5px!important;white-space:normal;overflow-wrap:anywhere}
.spl thead{display:table-header-group}
.spl .panel:has(table){break-inside:auto}
.spl tr:nth-child(even){background:#f5f9fb}
.spl .shot-detail{display:none}
.spl .appendix{break-before:page}
.spl .appendix td:first-child{width:24%}
.spl .appendix td{text-align:left}
.spl .chapter{margin:0;padding:8px 0 0;break-before:page}
.spl .match,.spl .match-pair,.spl .paired{break-inside:avoid}
.spl .paired>.panel{display:block}
.spl .paired .head{padding:8px 10px}
.spl .paired .match-label{color:#113954;font-size:18px;font-weight:bold}
.spl .match-pair table{table-layout:fixed}
.spl .match-pair table :is(td,th){font-size:12px!important;padding:6px 2px!important}
.spl .match-pair table :is(td,th):first-child{width:30%}
.spl .plot svg{max-width:100%;height:auto}
"""
# Riporta le informazioni accessibili solo con il puntatore in una tabella indicizzata.
DETAILS = """appendix => {
 for(const group of document.querySelectorAll('.paired')){
   const cards=[...group.children];
   for(let i=0;i<cards.length;i+=3){
     const pair=group.cloneNode(false);
     group.before(pair);pair.append(...cards.slice(i,i+3));
   }
   group.remove();
 }
 const root=document.querySelector('.spl'), rows=[];
 for(const item of appendix ? root.querySelectorAll('.metric-row[title],.shot-point,svg title') : []){
   const chart=item.closest('.paired')?.querySelector('.match-label')?.textContent;
   const panel=[chart,item.closest('.panel')?.querySelector('.head b')?.textContent].filter(Boolean).join(' · ') || 'Grafico';
   const label=item.matches('.metric-row')? item.firstElementChild.textContent : panel;
   const detail=item.getAttribute('title')||item.getAttribute('aria-label')||item.textContent;
   const last=rows.at(-1);
   if(item.matches('svg title') && last && last[0]===label && last[1].length<200)
      last[1]+='   /   '+detail;
   else rows.push([label,detail]);
 }
 if(rows.length){
   const section=document.createElement('div');
   section.className='appendix';
   section.innerHTML='<table><thead><tr><th>Grafico o metrica</th><th>Dettagli e definizioni</th></tr></thead><tbody></tbody></table>';
   for(const row of rows){
     const tr=section.querySelector('tbody').insertRow();
     for(const value of row)tr.insertCell().textContent=value;
   }
   root.append(section);
 }
 // Le classifiche possono superare il limite richiesto in caso di pari merito.
 for(const list of root.querySelectorAll('.leader-list')){
   const card=list.closest('.panel').parentElement;
   let after=card;
   while(list.children.length>20){
     const copy=card.cloneNode(true), tail=copy.querySelector('.leader-list');
     tail.replaceChildren(...[...list.children].slice(20,40));
     copy.querySelector('.head small').append(' · segue');
     after.after(copy); after=copy;
   }
 }
 // Gruppi di due schede indipendenti per evitare righe di griglia spezzate.
 for(const grid of root.querySelectorAll('.grid,.asym')){
   const cards=[...grid.children];
   for(let i=0;i<cards.length;i+=2){
     const pair=grid.cloneNode(false);
     grid.before(pair); pair.append(...cards.slice(i,i+2));
     if(pair.offsetHeight<1390)pair.style.breakInside='avoid';
   }
   grid.remove();
 }
}"""

def render(name,caption,body,plots=(),appendix=True):
    from playwright.sync_api import sync_playwright
    chrome=shutil.which('chromium') or shutil.which('google-chrome')
    mac=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if not chrome and mac.exists():
        chrome=str(mac)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--disable-dev-shm-usage'])
        try:
            page=browser.new_page(viewport={'width':1000,'height':1320})
            page.route('**/*',lambda route:route.abort())
            page.emulate_media(media='print')
            page.set_content(doc(name,caption,body))
            page.add_style_tag(content=PRINT)
            if plots:
                from plotly.offline import get_plotlyjs
                page.add_script_tag(content=get_plotlyjs())
                for i,spec in enumerate(plots):
                    page.evaluate("""async ([i,fig])=>{
                       const el=document.querySelectorAll('.plot')[i];
                       const width=el.clientWidth, height=fig.layout.height;
                       await Plotly.newPlot(el,fig.data,{...fig.layout,width},{staticPlot:true});
                       const url=await Plotly.toImage(el,{format:'svg',width,height});
                       Plotly.purge(el);
                       const img=new Image();img.src=url;img.width=width;img.height=height;
                       await img.decode();el.replaceChildren(img);
                    }""",[i,json.loads(spec)])
            page.evaluate(DETAILS,appendix)
            strip='width:100%;margin:0 12mm;color:#214763;font:9px Arial;display:flex;justify-content:space-between;padding:6px 0;'
            header=f'<div style="{strip}border-bottom:2px solid #147fac"><b>SAUDI PRO LEAGUE　 /　 ANALISI</b><b>{e(name)}</b></div>'
            footer=f'<div style="{strip}border-top:1px solid #bdd4df"><span>PannaData · Opta　 /　 {e(caption.split(" · ")[0])}　 /　 Dati retrospettivi</span><span><b class="pageNumber"></b>　/　<span class="totalPages"></span></span></div>'
            return page.pdf(format='A4',scale=.70,print_background=True,display_header_footer=True,
                header_template=header,footer_template=footer,
                margin=dict(top='15mm',bottom='15mm',left='12mm',right='12mm'))
        finally:
            browser.close()


def button(name,caption,body,file,plots=(),extra=None,appendix=True):
    key=hashlib.sha256((str(appendix)+name+caption+body+''.join(plots)).encode()).hexdigest()
    if st.button('Prepara PDF',key='make_'+key,width='stretch'):
        with st.spinner('Impaginazione del report…'):
            try:
                content=body if extra is None else extra()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    data=pool.submit(render,name,caption,content,plots,appendix).result()
                st.session_state['pdf_export']=(key,data)
            except Exception:
                import logging
                logging.exception('Generazione PDF')
                st.error('PDF non generato. Verifica la disponibilità di Chromium e riprova.')
    saved,data=st.session_state.get('pdf_export',(None,None))
    if saved==key:
        st.download_button('Scarica PDF',data,file+'.pdf','application/pdf',on_click='ignore',width='stretch')
