#!/usr/bin/env python3
"""Riduce data.json (calcolato SENZA Betfair) ai soli dati statistici per il sito pubblico.
Uso: python3 public_data.py data_senza_betfair.json public_data.json"""
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
M = [{k: m[k] for k in ("league", "country", "date", "time", "home", "away", "xg_home", "xg_away", "p")} for m in d["matches"]]
bt = d.get("backtest") or {}
f = (bt.get("models") or {}).get("finale", {})
out = {
    "generated": d["generated"], "window": d["window"], "matches": M,
    "leagues": [{k: l[k] for k in ("league", "country", "fixtures", "results_used", "last_result")} for l in d["leagues"]],
    "live": d.get("live"),
    "backtest": {"n": bt.get("n"), "base_rate": bt.get("base_rate"), "seasons": bt.get("seasons"),
                 "top10_hits": f.get("top10_hits"), "perfect": f.get("top10_perfect_weeks"), "weeks": f.get("weeks"),
                 "bottom10_00": f.get("bottom10_00"), "calibration": f.get("calibration"),
                 "results_only": ((bt.get("models") or {}).get("base") or {}).get("top10_hits")} if bt else None,
}
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
