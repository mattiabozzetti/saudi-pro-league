"""Verifica offline degli originali PannaData e del campione Abha V8."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent / "recupero"
SOURCE = ROOT / "parquet"
OLD = ROOT / "originali"
OUT = ROOT / "verifica"
OUT.mkdir(exist_ok=True)
SAUDI = [("competition", "=", "Saudi_League")]


def check_files(root, source, out):
    release = json.loads((root / "release.json").read_text())
    assets = {x["name"]: x for x in release["assets"]}
    manifest = []
    for path in sorted(source.glob("*.parquet")):
        asset = assets[path.name]
        with path.open("rb") as f:
            digest = "sha256:" + hashlib.file_digest(f, "sha256").hexdigest()
        if digest != asset["digest"] or path.stat().st_size != asset["size"]:
            raise ValueError(f"File discordante dalla release: {path.name}")
        manifest.append(dict(file=path.name, updated_at=asset["updated_at"], sha256=digest[7:],
                             rows=pq.ParquetFile(path).metadata.num_rows, url=asset["browser_download_url"]))
    pd.DataFrame(manifest).to_csv(out / "fonti.csv", index=False)


def audit_sources():
    check_files(ROOT, SOURCE, OUT)
    for path in OLD.glob("*.zip"):
        with ZipFile(path) as z:
            broken = z.testzip()
            if broken:
                raise ValueError(f"Archivio non valido: {path.name}, {broken}")
            for name in z.namelist():
                if name.endswith((".py", ".md", "xt_grid.csv", "xt_grids.csv", "dashboard.html")):
                    dest = ROOT / "sorgenti" / path.stem / name
                    if not dest.resolve().is_relative_to((ROOT / 'sorgenti').resolve()):
                        raise ValueError(name)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(name))


def coverage(source=SOURCE, out=OUT):
    fixtures = pd.read_parquet(source / "opta_fixtures.parquet", filters=SAUDI)
    lineups = pd.read_parquet(source / "opta_lineups.parquet", filters=SAUDI)
    players = pd.read_parquet(source / "opta_players.parquet")
    f = fixtures.query("match_status == 'Played'").set_index("match_id", verify_integrity=True).sort_values("match_date")
    events = source / "events_Saudi_League.parquet"
    count = pd.read_parquet(events, columns=["match_id"]).match_id.value_counts()
    old = pd.read_parquet(OLD / events.name, columns=["match_id"]).match_id.value_counts()
    f["eventi"] = count.reindex(f.index, fill_value=0)
    f["eventi_precedenti"] = old.reindex(f.index, fill_value=0)
    goals = pd.read_parquet(events, columns=["match_id","team_id","qualifier_json"],
                            filters=[("type_id","=",16), ("period_id","in",[1,2])])
    own = goals.qualifier_json.str.contains(r'"28"\s*:', na=False)
    for side, other in [("home","away"), ("away","home")]:
        scored = goals.team_id.eq(goals.match_id.map(f[side+"_team_id"]))
        conceded = goals.team_id.eq(goals.match_id.map(f[other+"_team_id"]))
        totals = goals.loc[(scored & ~own) | (conceded & own),"match_id"].value_counts()
        f[side+"_ricostruiti"] = totals.reindex(f.index, fill_value=0)
    f["score_ok"] = (f.home_ricostruiti == pd.to_numeric(f.home_score)) & (f.away_ricostruiti == pd.to_numeric(f.away_score))
    f["titolari"] = lineups.groupby("match_id").is_starter.sum()
    f["minuti_mancanti"] = lineups.minutes_played.isna().groupby(lineups.match_id).sum()
    f["idonea"] = f.eventi.ge(1000) & f.score_ok & f.titolari.eq(22) & f.minuti_mancanti.eq(0)
    keys = ["season","match_date","home_team","away_team","home_score","away_score","eventi",
            "eventi_precedenti","home_ricostruiti","away_ricostruiti","score_ok","titolari","minuti_mancanti","idonea"]
    f[keys].to_csv(out / "partite.csv")
    f.loc[~f.idonea,keys].to_csv(out / "eccezioni.csv")
    summary = f.groupby("season").agg(giocate=("season","size"),eventi=("eventi","sum"),
              punteggi_coincidenti=("score_ok","sum"),idonee=("idonea","sum"),ultima=("match_date","max"))
    summary.to_csv(out / "stagioni.csv")
    print(summary,summary.sum(numeric_only=True),sep="\n")
    print("Gare eventi fuori calendario giocato",len(count.index.difference(f.index)))
    latest = f[f.season.eq(f.season.max())]
    teams = pd.concat([latest.assign(team=latest[s+"_team"]) for s in ["home","away"]])
    overview = teams.groupby("team").agg(gare=("season","size"),eventi=("eventi","sum"),
               idonee=("idonea","sum"),ultima=("match_date","max"))
    overview.to_csv(out / "squadre.csv")
    print(overview)
    print("Doppioni formazione",lineups.duplicated(["match_id","team_id","player_id"]).sum())
    for name, df in [("calendario",fixtures),("formazioni",lineups),
                     ("giocatori",players[players.player_id.isin(lineups.player_id)])]:
        df.to_parquet(out / f"{name}_saudi.parquet",index=False)
    return f


def compare_v8(f):
    html = (OLD / "Abha_V8_IT.html").read_text()
    data,_ = json.JSONDecoder().raw_decode(html.split("const DATA=",1)[1])
    ids = [m["id"] for m in data["matches"]]
    sample = pd.read_parquet(SOURCE / "events_Saudi_League.parquet",
                             columns=["match_id","event_id","x","y","end_x","end_y","outcome","qualifier_json"],
                             filters=[("match_id","in",ids)])
    rows, values = [], []
    for m in data["matches"]:
        record = f.loc[m["id"]]
        assert (int(record.home_score),int(record.away_score)) == (m["hs"],m["as"])
        for event in m["events"]:
            rows.append(dict(match_id=m["id"],event_id=int(event["id"]),team_id=event["team"],player_id=event["pid"],
                             **{k:event.get(k) for k in ("xg","xt","psxg","vaep","voff","vdef")}))
        for team, stats in m["advanced"].items():
            values.append(dict(match_id=m["id"],team_id=team,**stats))
    reference = pd.DataFrame(rows)
    check = reference.merge(sample,how="left",validate="1:1",indicator=True)
    assert check._merge.eq("both").all()
    validate_models(check)
    reference.to_parquet(OUT / "abha_v8_eventi_riferimento.parquet",index=False)
    pd.DataFrame(values).to_csv(OUT / "abha_v8_squadre_riferimento.csv",index=False)
    (OUT / "abha_v8_metriche.json").write_text(json.dumps(data["labels"],ensure_ascii=False,indent=2))
    print("V8",len(ids),len(reference),len(data["labels"]),reference.loc[reference.team_id.eq(data["team"]),"vaep"].sum())


def validate_models(events):
    """Confronto sui soli eventi valorizzati nella versione V8, con precisione del report."""
    spec = json.loads(next((ROOT / "modelli").glob("*/parametri_logistici/xg_zekri/*.json")).read_text())
    shots = events.dropna(subset=["xg"]).copy()
    tags = shots.qualifier_json.map(json.loads)
    def has(code):
        return tags.map(lambda q: str(code) in q)
    context = np.select([has(9),has(26),has(25)|has(263),has(160),has(24),has(23),has(22)],
                        ["penalty","direct_fk","corner","throw_in","indirect_fk","fastbreak","open_play"],
                        default="unknown")
    dx,dy = (100-shots.x)*1.05, (shots.y-50)*.68
    shots["logdist"] = np.log1p(np.hypot(dx,dy))
    shots["angle"] = np.arctan2(7.32*dx,dx**2+dy**2-3.66**2)
    shots["dist2"],shots["angle2"] = shots.logdist**2, shots.angle**2
    shots["head"] = has(15).astype(int)
    shots["head_dist"] = shots["head"]*shots.logdist
    shots["head_angle"] = shots["head"]*shots.angle
    for col in spec["feature_order"]:
        if col.startswith("ctx_"):
            shots[col] = (context==col[4:]).astype(int)
    X = (shots[spec["feature_order"]].to_numpy()-spec["scaler_mean"])/spec["scaler_scale"]
    score = X @ spec["coef"][0]+spec["intercept"][0]
    xg = np.where(has(9),spec["penalty_reference_probability"],1/(1+np.exp(-score)))
    grid = pd.read_csv(next((ROOT / "sorgenti").glob("*/zekri_value/xt_grid.csv"))).sort_values("cell")
    assert grid.cell.tolist() == list(range(96))
    def value(x,y):
        cell = np.minimum((x*.12).astype(int),11) + 12*np.minimum((y*.08).astype(int),7)
        return grid.fixed.to_numpy()[cell]
    passes = events.dropna(subset=["xt"])
    xt = np.where(passes.outcome.eq(1),value(passes.end_x,passes.end_y),0)-value(passes.x,passes.y)
    actions = events.dropna(subset=["vaep"])
    checks = {"xG contestuale":shots.xg-xg,"xT fisso 12x8":passes.xt-xt,
              "Identità VAEP = offensivo + difensivo":actions.vaep-actions.voff-actions.vdef}
    result = []
    for name, diff in checks.items():
        assert len(diff) and diff.abs().le(1e-7).all(), (name,diff.abs().max())
        result.append(dict(controllo=name,eventi=len(diff),errore_massimo=diff.abs().max()))
    pd.DataFrame(result).to_csv(OUT / "confronto_v8.csv",index=False)


if __name__ == "__main__":
    audit_sources()
    compare_v8(coverage())
