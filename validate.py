#!/usr/bin/env python3
"""Controlla i dati prima di mettere online la pagina: se qualcosa non torna esce con errore
e il sito resta alla versione precedente."""
import json, sys, datetime as dt
d = json.load(open(sys.argv[1], encoding="utf-8"))
M = d.get("matches") or []
err = []
if len(M) < 5: err.append(f"troppe poche partite: {len(M)}")
bad = [m for m in M if not (0.5 < m["p"] < 1)]
if bad: err.append(f"{len(bad)} probabilità fuori scala")
if len({(m['home'], m['away'], m['date']) for m in M}) != len(M): err.append("partite duplicate")
age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(d["generated"])
if age > dt.timedelta(hours=2): err.append("dati non aggiornati")
if not d.get("backtest"): err.append("verifica storica mancante")
if err:
    print("ERRORE:", "; ".join(err)); sys.exit(1)
print(f"OK: {len(M)} partite")
