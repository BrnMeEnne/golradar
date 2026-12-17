"""Modello "almeno 1 gol" — funzioni condivise tra verifica storica (backtest.py) e pagina (build_data.py).

Livello 1 (per campionato, rifatto ogni settimana solo con partite già giocate):
  - Poisson sui GOL con attacco/difesa per squadra, separati casa/trasferta (shrinkage)
  - Poisson sui TIRI IN PORTA con la stessa struttura
Livello 2 (regressione logistica sulla probabilità di 0-0), con variabili:
  - gol attesi (livello 1), tiri in porta attesi (livello 1)
  - gol attesi impliciti nelle quote Over/Under 2.5 (se presenti)
  - arbitro (media gol delle sue partite precedenti, solo dove il dato esiste)
  - giorni di riposo delle due squadre
  - classifica: punti per partita, differenza, fase finale di stagione
  - meteo all'ora del calcio d'inizio: pioggia (mm) e vento (km/h)
"""
import csv, io, json, math, os, datetime as dt, urllib.request
import numpy as np
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__))
FD = "https://www.football-data.co.uk/mmz4281/{season}/{div}.csv"
HALF_LIFE, WINDOW = 180.0, 730
BIG5 = ["I1", "E0", "SP1", "D1", "F1"]


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 goal-page"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8-sig", errors="replace")


def pdate(s):
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except (ValueError, TypeError):
            pass
    return None


def fnum(x):
    try:
        v = float(x)
        return v if v > 1.0 else None
    except (TypeError, ValueError):
        return None


def over_prob(r, closing=False):
    """Probabilità Over 2.5 senza margine, dalla media dei bookmaker."""
    pre = "AvgC" if closing else "Avg"
    for a, b in ((f"{pre}>2.5", f"{pre}<2.5"), ("B365C>2.5" if closing else "B365>2.5", "B365C<2.5" if closing else "B365<2.5"),
                 ("BbAv>2.5", "BbAv<2.5")):
        o, u = fnum(r.get(a)), fnum(r.get(b))
        if o and u:
            return (1 / o) / (1 / o + 1 / u)
    return None


def probs_1x2(r):
    for pre in ("Avg", "B365", "BbAv"):
        o = [fnum(r.get(pre + k)) for k in "HDA"]
        if all(o):
            inv = [1 / x for x in o]; t = sum(inv)
            return [x / t for x in inv]
    return None


def p00_from_1x2(p):
    """Gol attesi di casa e trasferta coerenti con le probabilità 1X2 (Poisson indipendenti) -> P(0-0)."""
    from scipy.stats import poisson
    ks = np.arange(11)
    def res(x):
        lh, la = np.exp(x)
        ph, pa = poisson.pmf(ks, lh), poisson.pmf(ks, la)
        m = np.outer(ph, pa)
        return (np.tril(m, -1).sum() - p[0]) ** 2 + (np.triu(m, 1).sum() - p[2]) ** 2
    x = minimize(res, np.log([1.4, 1.1]), method="Nelder-Mead", options={"xatol": 1e-5, "fatol": 1e-10}).x
    lh, la = np.exp(x)
    return float(math.exp(-(lh + la))), float(lh), float(la)


def lam_from_over25(p):
    lo, hi = 0.05, 8.0
    for _ in range(50):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if 1 - math.exp(-m) * (1 + m + m * m / 2) < p else (lo, m)
    return (lo + hi) / 2


def parse_rows(txt, div, season):
    out = []
    for r in csv.DictReader(io.StringIO(txt)):
        d = pdate(r.get("Date"))
        if not d or not r.get("HomeTeam"):
            continue
        played = bool(r.get("FTHG"))
        def i(k):
            try:
                return int(float(r[k]))
            except (KeyError, ValueError, TypeError):
                return None
        out.append({"div": div, "season": season, "date": d, "time": (r.get("Time") or "").strip(),
                    "home": r["HomeTeam"].strip(), "away": r["AwayTeam"].strip(),
                    "hg": i("FTHG") if played else None, "ag": i("FTAG") if played else None,
                    "hst": i("HST"), "ast": i("AST"), "ref": (r.get("Referee") or "").strip(),
                    "p_over": over_prob(r), "p_over_close": over_prob(r, True), "p1x2": probs_1x2(r)})
    return out


def load_league(div, seasons, cache_dir=None):
    rows = []
    for s in seasons:
        fn = os.path.join(cache_dir, f"{s}-{div}.csv") if cache_dir else None
        try:
            txt = open(fn, encoding="utf-8-sig", errors="replace").read() if fn and os.path.exists(fn) else get(FD.format(season=s, div=div))
        except Exception:
            continue
        rows += [r for r in parse_rows(txt, div, s) if r["hg"] is not None]
    rows.sort(key=lambda r: r["date"])
    return rows


# ---------- Livello 1: Poisson attacco/difesa con differenze casa/trasferta ----------
def fit_poisson(rows, today, kh, ka, ridge=2.0, ridge_side=8.0):
    rows = [r for r in rows if r[kh] is not None and r[ka] is not None and 0 <= (today - r["date"]).days <= WINDOW]
    if len(rows) < 30:
        return None
    teams = sorted({t for r in rows for t in (r["home"], r["away"])})
    ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    h = np.array([ix[r["home"]] for r in rows]); a = np.array([ix[r["away"]] for r in rows])
    yh = np.array([r[kh] for r in rows], float); ya = np.array([r[ka] for r in rows], float)
    w = np.array([0.5 ** ((today - r["date"]).days / HALF_LIFE) for r in rows])

    def split(p):
        return p[0], p[1], p[2:2+n], p[2+n:2+2*n], p[2+2*n:2+3*n], p[2+3*n:]
    def nll(p):
        mu, hm, att, de, sa, sd = split(p)
        lh = mu + hm + att[h] + sa[h] - de[a] + sd[a]   # casa: attacco+lato, difesa trasferta
        la = mu + att[a] - sa[a] - de[h] - sd[h]
        Eh, Ea = np.exp(lh), np.exp(la)
        f = np.sum(w * (Eh - yh * lh + Ea - ya * la)) + ridge * (att @ att + de @ de) + ridge_side * (sa @ sa + sd @ sd)
        rh, ra = w * (Eh - yh), w * (Ea - ya)
        g = np.zeros_like(p); g[0] = rh.sum() + ra.sum(); g[1] = rh.sum()
        gatt = np.zeros(n); gde = np.zeros(n); gsa = np.zeros(n); gsd = np.zeros(n)
        np.add.at(gatt, h, rh); np.add.at(gatt, a, ra)
        np.add.at(gsa, h, rh); np.add.at(gsa, a, -ra)
        np.add.at(gde, a, -rh); np.add.at(gde, h, -ra)
        np.add.at(gsd, a, rh); np.add.at(gsd, h, -ra)
        g[2:2+n] = gatt + 2*ridge*att; g[2+n:2+2*n] = gde + 2*ridge*de
        g[2+2*n:2+3*n] = gsa + 2*ridge_side*sa; g[2+3*n:] = gsd + 2*ridge_side*sd
        return f, g
    p0 = np.zeros(2 + 4*n); p0[0] = math.log(max(yh.mean(), 0.3)); p0[1] = 0.15
    p = minimize(nll, p0, jac=True, method="L-BFGS-B").x
    mu, hm, att, de, sa, sd = split(p)
    return {"mu": mu, "home": hm, "ix": ix, "att": att, "def": de, "sa": sa, "sd": sd}


def predict_poisson(par, home, away):
    if par is None:
        return None
    i, j = par["ix"].get(home), par["ix"].get(away)
    g = lambda arr, k: arr[k] if k is not None else 0.0
    lh = math.exp(par["mu"] + par["home"] + g(par["att"], i) + g(par["sa"], i) - g(par["def"], j) + g(par["sd"], j))
    la = math.exp(par["mu"] + g(par["att"], j) - g(par["sa"], j) - g(par["def"], i) - g(par["sd"], i))
    return lh, la


# ---------- Contesto: riposo, classifica, arbitro ----------
class Context:
    """Scorre le partite in ordine di data e fornisce le variabili note PRIMA di ogni partita."""
    def __init__(self):
        self.last = {}; self.table = {}; self.ref = {}; self.lg = [0.0, 0]
        self.zero = {}   # (squadra, "H"/"A") -> lista di (data, non ha segnato, non ha subito)
        self.lgz = [0.0, 0.0, 0]  # partite in cui casa non segna, trasferta non segna, totale

    def features(self, r):
        d = r["date"]
        rest = [min((d - self.last[t]).days, 14) if t in self.last else 7 for t in (r["home"], r["away"])]
        key = (r["div"], r["season"])
        tb = self.table.get(key, {})
        ppg = [(tb[t][0] / tb[t][1]) if t in tb and tb[t][1] else 1.35 for t in (r["home"], r["away"])]
        played = [tb[t][1] if t in tb else 0 for t in (r["home"], r["away"])]
        nteams = max(len(tb), 18)
        frac = min(1.0, (sum(played) / 2) / (2 * (nteams - 1)))
        lg_avg = self.lg[0] / self.lg[1] if self.lg[1] else 2.7
        rs = self.ref.get(r["ref"]) if r["ref"] else None
        ref_ratio = ((rs[0] + 10 * lg_avg) / (rs[1] + 10)) / lg_avg if rs else 1.0
        lz = self.lgz
        base_h = (lz[0] + 5) / (lz[2] + 20) if lz[2] else 0.25; base_a = (lz[1] + 7) / (lz[2] + 20) if lz[2] else 0.33
        def rate(team, side, idx, base):
            hist = [x for x in self.zero.get((team, side), []) if (d - x[0]).days <= 400][-19:]
            return (sum(x[idx] for x in hist) + 6 * base) / (len(hist) + 6)
        # casa non segna: media tra "casa non segna in casa" e "trasferta tiene la porta inviolata fuori"
        ph0 = 0.5 * (rate(r["home"], "H", 1, base_h) + rate(r["away"], "A", 2, base_h))
        pa0 = 0.5 * (rate(r["away"], "A", 1, base_a) + rate(r["home"], "H", 2, base_a))
        return {"p00_team": ph0 * pa0, "rest_min": min(rest), "rest_short": float(min(rest) <= 3), "ppg_sum": sum(ppg),
                "ppg_diff": abs(ppg[0] - ppg[1]), "late": float(frac > 0.8), "ref": math.log(ref_ratio),
                "ref_known": float(rs is not None)}

    def update(self, r):
        for t in (r["home"], r["away"]):
            self.last[t] = r["date"]
        key = (r["div"], r["season"]); tb = self.table.setdefault(key, {})
        ph, pa = (3, 0) if r["hg"] > r["ag"] else (1, 1) if r["hg"] == r["ag"] else (0, 3)
        for t, p in ((r["home"], ph), (r["away"], pa)):
            s = tb.setdefault(t, [0, 0]); s[0] += p; s[1] += 1
        tot = r["hg"] + r["ag"]; self.lg[0] += tot; self.lg[1] += 1
        self.zero.setdefault((r["home"], "H"), []).append((r["date"], int(r["hg"] == 0), int(r["ag"] == 0)))
        self.zero.setdefault((r["away"], "A"), []).append((r["date"], int(r["ag"] == 0), int(r["hg"] == 0)))
        self.lgz[0] += r["hg"] == 0; self.lgz[1] += r["ag"] == 0; self.lgz[2] += 1
        if r["ref"]:
            s = self.ref.setdefault(r["ref"], [0, 0]); s[0] += tot; s[1] += 1


# ---------- Meteo ----------
_GEO = None
def city_of(team):
    global _GEO
    from stadiums import C
    if _GEO is None:
        _GEO = json.load(open(os.path.join(HERE, "geo.json")))
    c = C.get(team)
    return (c[0], c[1], _GEO.get(c[0])) if c else None


def kickoff_local_hour(r, cc):
    try:
        hh = int(r["time"].split(":")[0])
    except (ValueError, IndexError, AttributeError):
        hh = 15
    return hh if cc in ("GB", "PT") else hh + 1   # orari football-data = ora UK


class WeatherArchive:
    def __init__(self, folder):
        self.folder, self.cache = folder, {}
    def get(self, r):
        c = city_of(r["home"])
        if not c:
            return None
        city, cc, _ = c
        if city not in self.cache:
            fn = os.path.join(self.folder, f"{city}.json")
            if not os.path.exists(fn):
                self.cache[city] = None
            else:
                d = json.load(open(fn)); self.cache[city] = {t: (p, w) for t, p, w in zip(d["t"], d["p"], d["w"])}
        m = self.cache[city]
        if not m:
            return None
        hh = kickoff_local_hour(r, cc)
        vals = [m.get(f"{r['date'].isoformat()}T{h:02d}:00") for h in (hh, hh + 1)]
        vals = [v for v in vals if v and v[0] is not None and v[1] is not None]
        if not vals:
            return None
        return sum(v[0] for v in vals), max(v[1] for v in vals)


def weather_forecast(team, date, time_uk):
    c = city_of(team)
    if not c or not c[2]:
        return None
    city, cc, (lat, lon) = c
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=precipitation,wind_speed_10m"
           f"&timezone=auto&start_date={date.isoformat()}&end_date={date.isoformat()}")
    try:
        h = json.loads(get(url, 30))["hourly"]
    except Exception:
        return None
    m = {t: (p, w) for t, p, w in zip(h["time"], h["precipitation"], h["wind_speed_10m"])}
    hh = kickoff_local_hour({"time": time_uk}, cc)
    vals = [m.get(f"{date.isoformat()}T{x:02d}:00") for x in (hh, hh + 1)]
    vals = [v for v in vals if v and v[0] is not None]
    return (sum(v[0] for v in vals), max(v[1] for v in vals)) if vals else None


# ---------- Vettore di variabili per il livello 2 ----------
FEATURES = ["lam_goals", "lam_sot", "lam_mkt", "mkt_known", "ref", "ref_known", "rest_min", "rest_short",
            "ppg_sum", "ppg_diff", "late", "rain", "wind", "wx_known", "lam_1x2", "p00_team"]


def feature_row(lg, ls, ctx, p_over, wx, sot_per_goal, p1x2=None):
    lam_g = lg[0] + lg[1]
    lam_s = (ls[0] + ls[1]) / sot_per_goal if ls else lam_g
    lam_m = lam_from_over25(p_over) if p_over else lam_g
    rain, wind = wx if wx else (0.0, 15.0)
    return [lam_g, lam_s, lam_m, float(p_over is not None), ctx["ref"], ctx["ref_known"], ctx["rest_min"] / 7,
            ctx["rest_short"], ctx["ppg_sum"], ctx["ppg_diff"], ctx["late"], min(rain, 10.0), wind / 10,
            float(wx is not None),
            -math.log(p00_from_1x2(p1x2)[0]) if p1x2 else lam_g, ctx["p00_team"]]
