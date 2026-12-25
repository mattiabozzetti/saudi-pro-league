"""Aggiornamento locale verificato. Nessuna scrittura su GitHub."""
import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from prepara import build, DATA, ROOT, RAW
import pandas as pd
import verifica
from esporta import club_zip

RELEASE = 'https://api.github.com/repos/peteowen1/pannadata/releases/tags/opta-latest'
BASE = 'https://github.com/peteowen1/pannadata/releases/download/opta-latest/'
FILES = ('events_Saudi_League.parquet','opta_lineups.parquet','opta_fixtures.parquet','opta_players.parquet')


def download(url,dest):
    subprocess.run(['curl','-fsSL','--proto','=https','--retry','2','--connect-timeout','20',
                    '--max-time','900','-o',str(dest),url],check=True)


def assets(path):
    return {a['name']:a for a in json.loads(path.read_text())['assets']}


def prepare(stage,offline):
    source, out = stage/'parquet',stage/'verifica'
    source.mkdir()
    out.mkdir()
    if offline:
        shutil.copy2(RAW/'release.json',stage/'release.json')
    else:
        download(RELEASE,stage/'release.json')
    old,new = assets(RAW/'release.json'),assets(stage/'release.json')
    changed = []
    for name in FILES:
        if new[name]['browser_download_url'] != BASE+name:
            raise ValueError(f'URL inatteso per {name}')
        if new[name]['digest']==old[name]['digest'] and (RAW/'parquet'/name).is_file():
            os.link(RAW/'parquet'/name,source/name)
        elif not offline:
            print('Scarico',name,flush=True)
            download(BASE+name,source/name)
            changed.append(name)
        else:
            raise FileNotFoundError(name)
    verifica.check_files(stage,source,out)
    return changed


def check_seasons(f,all_years):
    eligible = f[f.idonea]
    years = set(eligible.season)
    if not years or not all(re.fullmatch(r'\d{4}-\d{4}',s) for s in years):
        raise ValueError('Stagioni mancanti o non riconosciute')
    rebuild = years.copy()
    for path in DATA.glob('*/info.json'):
        s = path.parent.name
        games = pd.read_parquet(path.parent/'squadre.parquet',columns=['match_id'])
        ids = set(eligible[eligible.season==s].index)
        lost = set(games.match_id)-ids
        if lost:
            raise ValueError(f'{s} perderebbe {len(lost)} gare. Aggiornamento annullato.')
        meta = json.loads(path.read_text())
        if not all_years and s!=max(years) and len(ids)==meta['partite'] and eligible.loc[list(ids),'eventi'].sum()==meta['eventi']:
            rebuild.discard(s)
    return sorted(rebuild,reverse=True)


def install(items):
    backup = RAW/'storico'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup.mkdir(parents=True)
    shutil.copytree(DATA,backup/'data',copy_function=os.link)
    installed = []
    try:
        for src,target in items:
            target.parent.mkdir(exist_ok=True,parents=True)
            old = backup/target.relative_to(ROOT)
            if target.exists() and not old.exists():
                old.parent.mkdir(parents=True,exist_ok=True)
                os.link(target,old)
            src.replace(target)
            installed.append((src,target,old))
    except BaseException:
        for src,target,old in reversed(installed):
            if old.exists():
                old.replace(target)
            else:
                target.replace(src)
        raise
    print('Versione precedente in',backup)


def refresh(stage,args):
    changed = prepare(stage,args.prova)
    if not changed and not (args.prova or args.tutte):
        print('I quattro Parquet sono già aggiornati.')
        return
    f = verifica.coverage(stage/'parquet',stage/'verifica')
    years = check_seasons(f,args.tutte)
    build(years,raw=stage,data=stage/'data')
    for s in years:
        frames = [pd.read_parquet(stage/'data'/s/(key+'.parquet')) for key in ('squadre','giocatori','azioni')]
        t,l,_ = frames
        ids = set(f[f.idonea & f.season.eq(s)].index)
        if set(t.match_id)!=ids or not t.groupby('match_id').size().eq(2).all() or set(l.match_id)!=ids:
            raise ValueError(f'Copertura incompleta per {s}')
        if l.duplicated(['match_id','team_id','player_id']).any():
            raise ValueError(f'Giocatori duplicati in {s}')
        out = stage/f'Saudi_Pro_League_{s}_{t.date.max()}.zip'
        out.write_bytes(club_zip(*frames,s,field_path=stage/'data'/s/'campo.parquet'))
        with ZipFile(out) as z:
            if z.testzip() or len(z.namelist())!=t.team.nunique()+4:
                raise ValueError(f'Archivio non valido per {s}')
        print(s,len(ids),'partite,',t.team.nunique(),'report di club')
    if args.prova:
        print('Prova completata. Nessun dato sostituito.')
        return
    items = [(stage/'parquet'/k,RAW/'parquet'/k) for k in changed]
    for folder,dest in [('verifica',RAW/'verifica'),('calcolati',RAW/'calcolati'),('data',DATA)]:
        items.extend((p,dest/p.relative_to(stage/folder)) for p in (stage/folder).rglob('*') if p.is_file())
    items.extend((p,ROOT/'report_generati'/p.name) for p in stage.glob('*.zip'))
    items.append((stage/'release.json',RAW/'release.json'))
    install(items)
    print('Aggiornamento completato. Ricarica Streamlit.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prova',action='store_true',help='Simula da file locali senza installare')
    parser.add_argument('--tutte',action='store_true',help='Ricalcola anche tutte le stagioni concluse')
    with (RAW/'.aggiorna.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with TemporaryDirectory(dir=RAW) as stage:
            refresh(Path(stage),parser.parse_args())
