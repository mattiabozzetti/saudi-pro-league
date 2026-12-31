"""Rigenera lo ZIP per il trasporto senza sorgenti grezze, segreti o pesi."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from indicatori import catalog

ROOT=Path(__file__).resolve().parent
FILES=['app.py','analytics.py','report.py','interattivo.py','esporta.py','campo.py','piazzati.py','catene.py','ranking.py','viste.py','indicatori.py',
       'pdf_report.py','packages.txt','requirements.txt','README.md','.gitignore']
if __name__=='__main__':
    dest=ROOT/'report_generati'
    dest.mkdir(exist_ok=True)
    catalog().to_csv(dest/'Metriche_individuali.csv',sep=';',index=False,encoding='utf-8-sig')
    archive=dest/'Saudi_Streamlit.zip'
    with ZipFile(archive.with_suffix('.tmp'),'w',compression=ZIP_DEFLATED,compresslevel=5) as z:
        for name in FILES:
            z.write(ROOT/name,name)
        for glob in ('data/*/*.parquet','data/*/info.json','data/metriche.json','data/modello_v9.html','styles/*.css','tests/*.py'):
            for path in sorted(ROOT.glob(glob)):
                z.write(path,path.relative_to(ROOT))
        z.writestr('.streamlit/config.toml',(ROOT/'.streamlit/config.toml').read_text().split('[server]')[0])
    with ZipFile(archive.with_suffix('.tmp')) as z:
        if z.testzip():raise ValueError('Archivio corrotto')
    archive.with_suffix('.tmp').replace(archive)
    print(archive)
