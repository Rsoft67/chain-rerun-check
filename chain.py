"""A small climate impact chain for one river catchment.

clean -> calibrate -> evaluate -> project (+0, +1, +2, +3 degrees) -> summarise

The model is deliberately simple: snow in five elevation bands, one soil
store, one fast and one slow store. It is here to give the ledger real work,
not to compete with a research model.
"""
import numpy as np

LAPSE = 0.0065        # degrees lost per metre
SNOW_LIMIT = 1.0      # below this temperature, rain falls as snow
LOW, HIGH = (0.5, 50, 0.5, 0.05, 0.002, 0.5), (8, 600, 5, 0.6, 0.05, 4)


def clean(raw):
    """Keep only values that are possible, and count what was removed."""
    q = np.array(raw["q"], float)
    bad = ~(q >= 0)
    q[bad] = np.nan
    return {"q": q, "p": raw["p"], "t": raw["t"], "month": raw["month"],
            "year": raw["year"], "doy": raw["doy"], "bands": raw["bands"],
            "lat": raw["lat"], "removed": int(bad.sum())}


def evaporation(t, doy, lat):
    """Possible evaporation from temperature and latitude (Oudin, 2005)."""
    f = np.radians(lat)
    d = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    r = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
    w = np.arccos(np.clip(-np.tan(f) * np.tan(d), -1, 1))
    ra = 37.6 * r * (w * np.sin(f) * np.sin(d) + np.cos(f) * np.cos(d) * np.sin(w))
    return np.maximum(0, ra * (t + 5) / 245)


def melt(snow, t, rate):
    return np.minimum(snow, rate * np.maximum(0, t))


def simulate(data, par, warming=0.0):
    """Daily flow in mm for one or many parameter sets at once."""
    par = np.atleast_2d(par).T
    rate, size, shape, fast, slow, perc = par
    t = data["t"] + warming
    pet = evaporation(t, data["doy"], data["lat"])
    n = par.shape[1]
    snow, soil = np.zeros((5, n)), size * 0.5
    up, down = np.zeros(n), np.full(n, 20.0)
    out = np.empty((len(t), n))
    gap = -LAPSE * np.asarray(data["bands"])[:, None]
    for i in range(len(t)):
        tb = t[i] + gap
        cold = tb < SNOW_LIMIT
        snow = snow + data["p"][i] * cold
        m = melt(snow, tb, rate)
        snow = snow - m
        water = (data["p"][i] * ~cold + m).mean(0)
        wet = np.minimum(1, soil / size)
        run = water * wet ** shape
        soil = soil + water - run
        extra = np.maximum(0, soil - size)
        soil = soil - extra
        soil = soil - np.minimum(soil, pet[i] * wet)
        up = up + run + extra
        go = np.minimum(up, perc)
        up, down = up - go, down + go
        a, b = up * fast, down * slow
        up, down = up - a, down - b
        out[i] = a + b
    return out


def score(sim, obs):
    """Kling-Gupta efficiency: 1 is perfect."""
    ok = ~np.isnan(obs)
    s, o = sim[ok], obs[ok][:, None]
    r = ((s - s.mean(0)) * (o - o.mean())).mean(0) / (s.std(0) * o.std())
    return 1 - np.sqrt((r - 1) ** 2 + (s.std(0) / o.std() - 1) ** 2
                       + (s.mean(0) / o.mean() - 1) ** 2)


def calibrate(data, first, last, tries, seed):
    keep = (data["year"] >= first) & (data["year"] <= last)
    part = {k: (v[keep] if np.ndim(v) and len(v) == len(keep) else v)
            for k, v in data.items()}
    par = np.random.default_rng(seed).uniform(LOW, HIGH, (tries, 6))
    s = score(simulate(part, par)[365:], part["q"][365:])
    return {"par": par[np.nanargmax(s)], "kge": float(np.nanmax(s))}


def evaluate(data, fit, first, last):
    keep = (data["year"] >= first) & (data["year"] <= last)
    sim = simulate(data, fit["par"])
    return {"kge": float(score(sim[keep], data["q"][keep])[0])}


def project(data, fit, warming):
    sim = simulate(data, fit["par"], warming)[365:, 0]
    m = data["month"][365:]
    return {"summer": float(sim[(m >= 7) & (m <= 9)].mean()),
            "winter": float(sim[(m == 12) | (m <= 2)].mean())}


def summarise(runs):
    base = runs[0]
    return {k: [round(100 * (r[k] / base[k] - 1), 1) for r in runs[1:]]
            for k in base}
