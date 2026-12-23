#!/usr/bin/env python3
"""Archivio delle stime pubblicate: salva l'ultima stima prima del calcio d'inizio e,
a partita giocata, il risultato da Football-Data.co.uk. Aggiunge a public.json l'elenco
delle partite stimate finite 0-0.
Uso: python3 public_archive.py full.json public.json archive/stime.json"""
import csv, io, json, os, sys, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import get, pdate, season_codes, FD

full_fn, pub_fn, arc_fn = sys.argv[1:4]
full = json.load(open(full_fn, encoding="utf-8"))
pub = json.load(open(pub_fn, encoding="utf-8"))
try:
    arc = json.load(open(arc_fn, encoding="utf-8"))
except (FileNotFoundError, ValueError):
    arc = {"since": None, "matches": {}}
A = arc["matches"]
rome = ZoneInfo("Europe/Rome")
now = dt.datetime.now(rome)
arc["since"] = arc["since"] or now.date().isoformat()

# 1) aggiorno la stima delle partite non ancora iniziate
for m in full["matches"]:
    try:
        ko = dt.datetime.fromisoformat(f"{m['date']}T{m.get('time') or '23:59'}").replace(tzinfo=rome)
    except ValueError:
        continue
    if ko <= now:
        continue
    k = f"{m['div']}|{m['date']}|{m['home']}|{m['away']}"
    e = A.get(k, {})
    e.update({x: m[x] for x in ("div", "league", "country", "date", "time", "home", "away")})
    e["p"] = round(m["p"], 4)
    A[k] = e

# 2) risultati delle partite giocate
todo = {}
for k, e in A.items():
    if "hg" not in e and e["date"] < now.date().isoformat():
        todo.setdefault(e["div"], []).append(e)
for div, L in todo.items():
    cur = season_codes(dt.date.fromisoformat(L[0]["date"]))[0]
    try:
        rows = list(csv.DictReader(io.StringIO(get(FD.format(season=cur, div=div)))))
    except Exception as ex:
        print("! risultati", div, ex, file=sys.stderr)
        continue
    res = {}
    for r in rows:
        d = pdate(r.get("Date", ""))
        if d and r.get("FTHG", "") != "" and r.get("FTAG", "") != "":
            res[(r["HomeTeam"], r["AwayTeam"])] = (d, int(float(r["FTHG"])), int(float(r["FTAG"])))
    for e in L:
        x = res.get((e["home"], e["away"]))
        if x and abs((x[0] - dt.date.fromisoformat(e["date"])).days) <= 3:
            e["hg"], e["ag"] = x[1], x[2]

# 3) tolgo le partite mai giocate da più di 30 giorni (rinviate)
lim = (now.date() - dt.timedelta(days=30)).isoformat()
for k in [k for k, e in A.items() if "hg" not in e and e["date"] < lim]:
    del A[k]

os.makedirs(os.path.dirname(arc_fn) or ".", exist_ok=True)
json.dump(arc, open(arc_fn, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)

done = [e for e in A.values() if "hg" in e]
zeros = sorted((e for e in done if e["hg"] == 0 and e["ag"] == 0), key=lambda e: (e["date"], e["time"] or ""), reverse=True)
pub["archive"] = {"since": arc["since"], "settled": len(done),
                  "zeros": [{x: e[x] for x in ("league", "country", "date", "time", "home", "away", "p")} for e in zeros]}
hits = [e for e in done if e["hg"] + e["ag"] > 0]
pub["archive"]["hits"] = len(hits)
if done and not (pub.get("live") or {}).get("all"):
    pub["live"] = {"since": arc["since"], "source": "archive",
                   "all": {"n": len(done), "hits": len(hits), "avg_p": round(sum(e["p"] for e in done) / len(done), 4)}}
json.dump(pub, open(pub_fn, "w", encoding="utf-8"), ensure_ascii=False)
print(f"archivio: {len(A)} partite, {len(done)} giocate, {len(zeros)} finite 0-0")
