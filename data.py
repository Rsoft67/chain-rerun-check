"""Read CAMELS-CH (Hoege et al., CC BY 4.0) and choose the catchments by rule."""
import csv
import io
import zipfile

import numpy as np

ROOT = "camels_ch/"


def table(z, name):
    text = z.read(ROOT + name).decode("latin-1")
    lines = [x for x in text.splitlines() if not x.startswith("#")]
    return {r["gauge_id"]: r for r in csv.DictReader(lines)}


def choose(z, n):
    """Swiss rivers, 50 to 500 km2, no glacier, no reservoir, few gaps."""
    s = "static_attributes/CAMELS_CH_"
    topo = table(z, s + "topographic_attributes.csv")
    ice = table(z, s + "glacier_attributes.csv")
    man = table(z, s + "humaninfluence_attributes.csv")
    ok = [g for g, r in topo.items()
          if r["country"] == "CH" and r["water_body_type"] == "stream"
          and 50 <= float(r["area"]) <= 500
          and float(ice[g]["glac_area"] or 0) == 0
          and float(man[g]["num_reservoir"] or 0) == 0]
    out = {}
    for g in ok:
        raw = read(z, g, topo[g])
        if np.isnan(raw["q"]).mean() < 0.01 and not np.isnan(raw["p"] + raw["t"]).any():
            out[g] = (topo[g]["water_body_name"] + ", " + topo[g]["gauge_name"], raw)
        if len(out) == n:
            break
    return out


def read(z, g, r):
    text = z.read(f"{ROOT}timeseries/observation_based/CAMELS_CH_obs_based_{g}.csv")
    a = np.genfromtxt(io.BytesIO(text), delimiter=",", skip_header=1,
                      usecols=(2, 4, 6), missing_values="NaN")
    days = np.arange("1981-01-01", "2021-01-01", dtype="datetime64[D]")[:len(a)]
    year = days.astype("datetime64[Y]").astype(int) + 1970
    month = days.astype("datetime64[M]").astype(int) % 12 + 1
    doy = (days - days.astype("datetime64[Y]")).astype(int) + 1
    h = [float(r["elev_percentile" + p]) for p in ("10", "25", "50", "75", "90")]
    return {"q": a[:, 0], "p": a[:, 1], "t": a[:, 2], "year": year, "month": month,
            "doy": doy, "bands": [x - float(r["elev_mean"]) for x in h],
            "lat": float(r["gauge_lat"])}
