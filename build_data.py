#!/usr/bin/env python3
"""(Vedi model.py e backtest.py per il modello.)
Calcola, per i prossimi 7 giorni, la probabilità che ogni partita dei
massimi campionati europei finisca con almeno 1 gol (cioè NON 0-0).

Fonti (gratuite, senza chiave):
  - football-data.co.uk  : risultati stagione corrente e precedente + quote (fixtures.csv)
  - openfootball (GitHub): calendario delle prossime giornate

Modello:
  1. Poisson attacco/difesa per squadra (stile Dixon-Coles), con pesi che
     decadono nel tempo (emivita 180 giorni) e una leggera regolarizzazione.
  2. Correzione per campionato della frequenza reale di 0-0.
  3. Se ci sono quote Over/Under 2.5, la probabilità del mercato viene
     mediata 50/50 con quella del modello.

Uso:  python3 build_data.py OUT.json
"""
import csv, io, json, math, os, sys, datetime as dt, urllib.request, difflib
import numpy as np
from scipy.optimize import minimize

FD = "https://www.football-data.co.uk/mmz4281/{season}/{div}.csv"
FIX = "https://www.football-data.co.uk/fixtures.csv"
OF = "https://raw.githubusercontent.com/openfootball/football.json/master/{season}/{code}.json"

LEAGUES = {  # div: (nome, paese, codice openfootball o None)
    "I1": ("Serie A", "Italia", "it.1"),
    "E0": ("Premier League", "Inghilterra", "en.1"),
    "SP1": ("LaLiga", "Spagna", "es.1"),
    "D1": ("Bundesliga", "Germania", "de.1"),
    "F1": ("Ligue 1", "Francia", "fr.1"),
    "N1": ("Eredivisie", "Paesi Bassi", "nl.1"),
    "P1": ("Primeira Liga", "Portogallo", "pt.1"),
    "B1": ("Pro League", "Belgio", None),
    "T1": ("Süper Lig", "Turchia", None),
    "G1": ("Super League", "Grecia", None),
    "SC0": ("Premiership", "Scozia", None),
}

# openfootball -> football-data, dove il confronto automatico sbaglia
ALIASES = {
    "Manchester City FC": "Man City", "Manchester United FC": "Man United",
    "Nottingham Forest FC": "Nott'm Forest", "Brighton & Hove Albion FC": "Brighton",
    "Athletic Club": "Ath Bilbao", "Club Atlético de Madrid": "Ath Madrid",
    "RCD Espanyol de Barcelona": "Espanol", "Rayo Vallecano de Madrid": "Vallecano",
    "Real Betis Balompié": "Betis", "Real Sociedad de Fútbol": "Sociedad",
    "Real Racing Club de Santander": "Santander", "RC Deportivo La Coruña": "La Coruna",
    "FC Internazionale Milano": "Inter", "AC Milan": "Milan",
    "FC Bayern München": "Bayern Munich", "Borussia Mönchengladbach": "M'gladbach",
    "Eintracht Frankfurt": "Ein Frankfurt", "1. FC Köln": "FC Koln",
    "Paris Saint-Germain FC": "Paris SG", "Olympique Lyonnais": "Lyon",
    "Olympique de Marseille": "Marseille", "Racing Club de Lens": "Lens",
    "Stade Brestois 29": "Brest", "AFC Ajax": "Ajax", "AZ": "AZ Alkmaar",
    "NEC": "Nijmegen", "PSV": "PSV Eindhoven", "PEC Zwolle": "Zwolle",
    "Fortuna Sittard": "For Sittard", "ADO Den Haag": "Den Haag",
    "SC Cambuur-Leeuwarden": "Cambuur", "Feyenoord Rotterdam": "Feyenoord",
    "Sport Lisboa e Benfica": "Benfica", "Sporting Clube de Braga": "Sp Braga",
    "Sporting Clube de Portugal": "Sp Lisbon", "Vitória Guimarães": "Guimaraes",
    "CF Estrela da Amadora": "Estrela", "Académico de Viseu FC": "Academico Viseu",
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 goal-page"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8-sig", errors="replace")


def season_codes(today):
    y = today.year if today.month >= 7 else today.year - 1
    cur = f"{y % 100:02d}{(y + 1) % 100:02d}"
    prev = f"{(y - 1) % 100:02d}{y % 100:02d}"
    return cur, prev, f"{y}-{str(y + 1)[2:]}"


def pdate(s):
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def to_fd(name, teams):
    if name in ALIASES and ALIASES[name] in teams:
        return ALIASES[name]
    if name in teams:
        return name
    import re
    base = re.sub(r"\b(FC|AFC|CF|SC|AC|AS|US|SS|SSC|CA|CD|UD|RC|RCD|BC|SV|TSG|SBV|ACF|AJ|OGC|ES|GD|CS|1\.|FSV|04|05|07|29|1899|1901|1907|1909|1913|1963|'65|Calcio|Club)\b", " ", name)
    base = " ".join(base.split())
    m = difflib.get_close_matches(base, teams, n=1, cutoff=0.5) or difflib.get_close_matches(name, teams, n=1, cutoff=0.4)
    return m[0] if m else None


BOOKS = {"B365": "Bet365", "BFD": "Betfred", "BV": "BetVictor", "BW": "Bwin", "PP": "Paddy Power", "SKB": "Sky Bet"}


def find_surebets(odds, today, end):
    """Cerca, nelle quote di fixtures.csv, combinazioni con somma delle probabilità implicite < 100%.
    Restituisce anche le 'quasi surebet' (margine sotto il 2%)."""
    def f(x):
        try:
            v = float(x); return v if v > 1 else None
        except (TypeError, ValueError):
            return None
    out = []
    for (div, ht, at), (d, r) in odds.items():
        if div not in LEAGUES or not (today <= d <= end):
            continue
        # 1X2: miglior quota per esito tra i bookmaker con nome
        best = []
        for k, lab in (("H", "1"), ("D", "X"), ("A", "2")):
            c = [(f(r.get(b + k)), name) for b, name in BOOKS.items() if f(r.get(b + k))]
            if c:
                best.append((lab,) + max(c))
        markets = []
        if len(best) == 3:
            markets.append(("1X2", best))
        ov = [(f(r.get(b + ">2.5")), n) for b, n in (("B365", "Bet365"), ("Max", "miglior quota di mercato")) if f(r.get(b + ">2.5"))]
        un = [(f(r.get(b + "<2.5")), n) for b, n in (("B365", "Bet365"), ("Max", "miglior quota di mercato")) if f(r.get(b + "<2.5"))]
        if ov and un:
            markets.append(("Over/Under 2,5", [("Over",) + max(ov), ("Under",) + max(un)]))
        for mk, outs in markets:
            inv = sum(1 / o for _, o, _ in outs)
            if inv < 1.02:
                out.append({"date": d.isoformat(), "time": r.get("Time", ""), "league": LEAGUES[div][0], "home": ht, "away": at,
                            "market": mk, "sum": round(inv, 4), "profit": round((1 / inv - 1) * 100, 2),
                            "legs": [{"outcome": o, "odds": q, "book": b, "stake": round(100 * (1 / q) / inv, 2)} for o, q, b in outs]})
    out.sort(key=lambda x: x["sum"])
    return out[:15]


def live_stats():
    """Precisione reale dal database storico (goal_history.sqlite): ultima previsione prima del calcio d'inizio vs esito."""
    import sqlite3
    here = os.path.dirname(os.path.abspath(__file__))
    for fn in (os.environ.get("GOAL_DB", ""), os.path.join(here, "goal_history.sqlite"), os.path.join(here, "db", "goal_history.sqlite")):
        if fn and os.path.exists(fn):
            break
    else:
        return None
    try:
        c = sqlite3.connect(fn)
        q = c.execute("""SELECT s.p, r.over05, s.scope FROM snapshots s JOIN results r ON r.match_key = s.match_key
                         WHERE r.over05 IS NOT NULL AND s.taken_at = (SELECT MAX(taken_at) FROM snapshots s2
                         WHERE s2.match_key = s.match_key AND s2.kickoff_date || 'T' || s2.kickoff_time > substr(s2.taken_at, 1, 16))""").fetchall()
        if not q:
            q = c.execute("""SELECT s.p, r.over05, s.scope FROM snapshots s JOIN results r ON r.match_key = s.match_key
                             WHERE r.over05 IS NOT NULL AND s.taken_at = (SELECT MAX(taken_at) FROM snapshots s2 WHERE s2.match_key = s.match_key)""").fetchall()
        since = c.execute("SELECT MIN(taken_at) FROM snapshots").fetchone()[0]
    except Exception:
        return None
    def agg(rows):
        return {"n": len(rows), "hits": sum(o for _, o, _ in rows), "avg_p": round(sum(p for p, _, _ in rows) / len(rows), 4) if rows else None}
    return {"since": since, "all": agg(q), "high": agg([r for r in q if r[0] >= 0.97])}


def main(out):
    import model as Mo
    from zoneinfo import ZoneInfo
    coefs = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_coefs.json")))
    def stage2(**feat):
        # limito i valori all'intervallo visto nello storico, per non estrapolare
        vals = [min(max(feat[f], m - 4 * s), m + 4 * s) for f, m, s in zip(coefs["features"], coefs["mu"], coefs["sd"])]
        z = coefs["intercept"] + sum(c * (v - m) / s for c, v, m, s in zip(coefs["coef"], vals, coefs["mu"], coefs["sd"]))
        return 1 - 1 / (1 + math.exp(-z))
    today = dt.datetime.now(ZoneInfo("Europe/Rome")).date()
    end = today + dt.timedelta(days=6)
    cur, prev, of_season = season_codes(today)
    prev2 = f"{(int(prev[:2]) - 1) % 100:02d}{prev[:2]}"
    try:
        fixtxt = list(csv.DictReader(io.StringIO(get(FIX))))
    except Exception as e:
        print("! fixtures.csv:", e, file=sys.stderr); fixtxt = []
    odds = {}
    for r in fixtxt:
        d = pdate(r.get("Date", ""))
        if d:
            odds[(r["Div"], r["HomeTeam"], r["AwayTeam"])] = (d, r)

    # Betfair Exchange: file prodotto dallo script sul PC dell'utente (Betfair blocca i server fuori dai paesi autorizzati)
    bf, bf_status = {}, "non disponibile"
    bf_file = os.environ.get("BETFAIR_FILE", "/tmp/betfair_odds.json")
    try:
        j = json.load(open(bf_file, encoding="utf-8"))
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(j["generated"])).total_seconds() / 3600
        if not j.get("ok"):
            bf_status = f"errore sul PC: {j.get('error', '')[:120]}"
        elif age > 3:
            bf_status = f"dati vecchi di {age:.0f} ore (PC spento?)"
        else:
            bf = {(m["div"], m["home"], m["away"], m["date"]): m for m in j["markets"]}
            bf_status = f"ok, {len(bf)} partite, aggiornato {j['generated'][11:16]} UTC"
    except FileNotFoundError:
        pass
    except Exception as e:
        bf_status = f"errore lettura: {e}"
    print("Betfair:", bf_status, file=sys.stderr)

    # storico delle quote: ogni volta che cambiano salvo un'istantanea (prima = apertura, ultima = attuale)
    hist_fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), "odds_history.json")
    try:
        hist = json.load(open(hist_fn))
    except Exception:
        hist = {}
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    for (dv, ht, at), (d, r) in odds.items():
        po = Mo.over_prob(r)
        if dv not in LEAGUES or po is None or d < today - dt.timedelta(days=2):
            continue
        k = f"{dv}|{d.isoformat()}|{ht}|{at}"
        snap = {"t": now, "p_over25": round(po, 4), "p1x2": [round(x, 4) for x in (Mo.probs_1x2(r) or [])]}
        lst = hist.setdefault(k, [])
        if not lst or lst[-1]["p_over25"] != snap["p_over25"] or lst[-1]["p1x2"] != snap["p1x2"]:
            lst.append(snap)
    # mappa i nomi Betfair su quelli football-data e registra le istantanee Betfair
    bf_by = {}
    if bf:
        teams_by_div = {}
        for (dv, h, a, d), rec in bf.items():
            if dv not in LEAGUES:
                continue
            if dv not in teams_by_div:
                rows_cur = Mo.load_league(dv, [cur])
                teams_by_div[dv] = sorted({t for r in rows_cur for t in (r["home"], r["away"])})
            ht, at = to_fd(h, teams_by_div[dv]), to_fd(a, teams_by_div[dv])
            if not ht or not at:
                print(f"  ? Betfair nomi non trovati: {h} / {a}", file=sys.stderr); continue
            bf_by[(dv, ht, at)] = dict(rec, date=d)
            k = f"{dv}|{d}|{ht}|{at}"
            snap = {"t": now, "src": "betfair", "p_over05": rec.get("p_over05"), "p_over25": rec.get("p_over25"), "p1x2": rec.get("p1x2") or []}
            lst = hist.setdefault(k, [])
            last_bf = [x for x in lst if x.get("src") == "betfair"]
            if not last_bf or (last_bf[-1].get("p_over05"), last_bf[-1].get("p_over25")) != (snap["p_over05"], snap["p_over25"]):
                lst.append(snap)
    cutoff = (today - dt.timedelta(days=60)).isoformat()
    hist = {k: v for k, v in hist.items() if k.split("|")[1] >= cutoff}
    json.dump(hist, open(hist_fn, "w"), indent=0)
    live = live_stats()

    matches, leagues_info = [], []
    bt = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest.json")))
    for div, (lname, country, of_code) in LEAGUES.items():
        rows = Mo.load_league(div, [prev2, prev, cur])
        if not rows:
            continue
        pg = Mo.fit_poisson(rows, today, "hg", "ag")
        ps = Mo.fit_poisson(rows, today, "hst", "ast")
        recent = [r for r in rows if (today - r["date"]).days <= 365 and r["hst"] is not None]
        spg = sum(r["hst"] + r["ast"] for r in recent) / max(1, sum(r["hg"] + r["ag"] for r in recent))
        ctx = Mo.Context()
        for r in rows:
            ctx.update(r)
        played = {(r["home"], r["away"]) for r in rows if r["season"] == cur}
        cur_teams = sorted({t for r in rows if r["season"] == cur for t in (r["home"], r["away"])})
        fixtures = {}
        if of_code:
            try:
                ofm = json.loads(get(OF.format(season=of_season, code=of_code)))["matches"]
            except Exception as e:
                print(f"  ! openfootball {of_code}: {e}", file=sys.stderr); ofm = []
            for x in ofm:
                d = dt.date.fromisoformat(x["date"])
                if not (today <= d <= end):
                    continue
                ht, at = to_fd(x["team1"], cur_teams), to_fd(x["team2"], cur_teams)
                if not ht or not at:
                    print(f"  ? nomi non trovati: {x['team1']} / {x['team2']}", file=sys.stderr); continue
                fixtures[(ht, at)] = {"date": d, "time": x.get("time", ""), "round": x.get("round", "")}
        for (dv, ht, at), (d, r) in odds.items():
            if dv == div and today <= d <= end:
                fixtures.setdefault((ht, at), {"date": d, "time": "", "round": ""})
        n_here = 0
        for (ht, at), info in fixtures.items():
            if (ht, at) in played:
                continue
            lh, la = Mo.predict_poisson(pg, ht, at)
            sh, sa = Mo.predict_poisson(ps, ht, at) if ps else (None, None)
            lam_sot = (sh + sa) / spg if sh else lh + la
            o = odds.get((div, ht, at)); po = Mo.over_prob(o[1]) if o else None
            b = bf_by.get((div, ht, at), {})
            if b.get("p_over25"):
                po = b["p_over25"]
            hk = f"{div}|{info['date'].isoformat()}|{ht}|{at}" if not o else f"{div}|{o[0].isoformat()}|{ht}|{at}"
            if b.get("start"):   # data e ora ufficiali da Betfair (ora italiana)
                st = dt.datetime.fromisoformat(b["start"]).astimezone(ZoneInfo("Europe/Rome"))
                info = dict(info, date=st.date(), time=st.strftime("%H:%M"))
                hk = f"{div}|{b['date']}|{ht}|{at}"
            hh = hist.get(hk, []) or hist.get(f"{div}|{info['date'].isoformat()}|{ht}|{at}", [])
            move = None
            hb = [x for x in hh if x.get("p_over05")]
            if hb:
                move = {"first": hb[0]["t"], "last": hb[-1]["t"], "n": len(hb), "p_open": hb[0]["p_over05"], "src": "Betfair Over 0,5"}
            elif [x for x in hh if x.get("p_over25")]:
                h25 = [x for x in hh if x.get("p_over25")]
                l0, l1 = Mo.lam_from_over25(h25[0]["p_over25"]), Mo.lam_from_over25(h25[-1]["p_over25"])
                move = {"first": h25[0]["t"], "last": h25[-1]["t"], "n": len(h25), "lam_open": round(l0, 2), "lam_now": round(l1, 2),
                        "p_open": round(stage2(lam_mkt=l0, lam_sot=0), 4)}
            lam_mkt = Mo.lam_from_over25(po) if po else None
            # senza quote uso i gol attesi del modello (gol + tiri in porta)
            p = stage2(lam_mkt=lam_mkt if lam_mkt else 0.5 * (lh + la) + 0.5 * lam_sot, lam_sot=lam_sot)
            src = "quote Over/Under 2,5" if lam_mkt else "modello squadre"
            if b.get("p_over05") and b.get("matched", 0) >= 500:
                p = b["p_over05"]; src = "Betfair Over 0,5"
            # controllo incrociato: tre stime indipendenti della probabilità di 0-0
            cc = bt["cross"]["coefs"]
            def cal(k, v):
                a, b = cc[k]; return 1 / (1 + math.exp(-(a + b * v)))
            p1 = b.get("p1x2") or (Mo.probs_1x2(o[1]) if o else None)
            feat = ctx.features({"home": ht, "away": at, "date": info["date"], "div": div, "season": cur, "ref": ""})
            cross = {"ou": round(cal("ou", lam_mkt), 4) if lam_mkt else None,
                     "x12": round(cal("1x2", -math.log(Mo.p00_from_1x2(p1)[0])), 4) if p1 else None,
                     "team": round(cal("team", -math.log(feat["p00_team"])), 4)}
            matches.append({
                "div": div, "league": lname, "country": country, "round": info["round"],
                "date": info["date"].isoformat(), "time": info["time"], "home": ht, "away": at,
                "xg_home": round(lh, 2), "xg_away": round(la, 2), "sot_goals": round(lam_sot, 2),
                "mkt_goals": None if lam_mkt is None else round(lam_mkt, 2),
                "p_over25_market": None if po is None else round(po, 4), "p": round(p, 4), "src": src, "cross": cross, "move": move,
                "mid05": b.get("mid05"), "p_bf05": b.get("p_over05"), "matched": round(b.get("matched", 0)),
            })
            n_here += 1
        leagues_info.append({"div": div, "league": lname, "country": country, "fixtures": n_here,
                             "results_used": len(rows), "last_result": max(r["date"] for r in rows).isoformat()})
        print(f"{div}: {n_here} partite, {len(rows)} risultati", file=sys.stderr)
    surebets = find_surebets(odds, today, end)
    # tutte le partite di calcio di oggi e domani su Betfair, qualsiasi competizione
    daily = []
    tz = ZoneInfo("Europe/Rome")
    for (dv, h, a, d), rec in bf.items():
        st = dt.datetime.fromisoformat(rec["start"]).astimezone(tz)
        if not (today <= st.date() <= today + dt.timedelta(days=1)):
            continue
        if rec.get("p_over05") and rec.get("matched05", 0) >= 100:
            pd, src = rec["p_over05"], "Betfair Over 0,5"
        elif rec.get("p_over25"):
            pd, src = stage2(lam_mkt=Mo.lam_from_over25(rec["p_over25"]), lam_sot=0), "Betfair Over 2,5"
        else:
            continue
        # tracciamento: istantanea della probabilità a ogni cambiamento
        hk = f"ALL|{st.date().isoformat()}|{h}|{a}"
        lst = hist.setdefault(hk, [])
        if not lst or lst[-1]["p"] != round(pd, 4):
            lst.append({"t": now, "p": round(pd, 4), "src": src})
        move = {"p_open": lst[0]["p"], "first": lst[0]["t"], "n": len(lst)}
        daily.append({"competition": rec.get("competition", ""), "home": h, "away": a, "date": st.date().isoformat(),
                      "time": st.strftime("%H:%M"), "p": round(pd, 4), "src": src, "matched": round(rec.get("matched", 0)),
                      "mid05": rec.get("mid05"),
                      "move": move})
    daily.sort(key=lambda x: -x["p"])
    json.dump(hist, open(hist_fn, "w"), indent=0)
    matches.sort(key=lambda m: (-m["p"], -(m["mkt_goals"] or m["xg_home"] + m["xg_away"])))
    bt = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest.json")))
    json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
               "window": [today.isoformat(), end.isoformat()], "backtest": bt, "betfair": bf_status,
               "leagues": leagues_info, "matches": matches, "surebets": surebets, "daily": daily, "live": live}, open(out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main(sys.argv[1] if len(sys.argv) > 1 else "data.json")
