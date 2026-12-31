# chain-rerun-check

You change one thing in a long modelling chain. Which steps must run again? If you run too much, you wait and you pay. If you run too little, you publish an old result, and nothing warns you.

This small Python project gives each step a fingerprint made of its data, its settings, its code and the numpy version. It reuses a result only when the fingerprint is the same, and it can say in words why a step had to run again.

## Real data

24 Swiss rivers from [CAMELS-CH](https://doi.org/10.5281/zenodo.7784632), chosen by rule: 50 to 500 km², no glacier, no reservoir, less than 1 % of missing days. Daily flow, rain and temperature from 1981 to 2020.

For each river, the chain has 8 steps: clean, calibrate, evaluate, project (+0, +1, +2, +3 degrees), summarise. That makes 192 steps.

## One change at a time

I compare three habits with a full run of everything:

- **by name**: reuse a result when the river, the step and the settings have the same name;
- **by date**: run a river again when one of its files has a newer date;
- **by content**: this project.

"Wrong" is the number of old results served as if they were good.

| Change | By name: run again / wrong | By date: run again / wrong | By content: run again / wrong |
|---|---|---|---|
| Nothing changed | 0 / 0 | 0 / 0 | 0 / 0 |
| Data file saved again, same numbers | 0 / 0 | 192 / 0 | 0 / 0 |
| Comment and layout of the code changed | 0 / 0 | 192 / 0 | 0 / 0 |
| Evaluation years changed | 24 / 0 | 192 / 0 | 24 / 0 |
| One warming step added (216 steps) | 48 / 0 | 216 / 0 | 48 / 0 |
| Random seed changed | 168 / 0 | 192 / 0 | 168 / 0 |
| One flow value corrected, calibration years | 0 / 2 | 8 / 0 | 7 / 0 |
| One flow value corrected, evaluation years | 0 / 2 | 8 / 0 | 7 / 0 |
| Same correction, file keeps an old date | 0 / 2 | 0 / 2 | 7 / 0 |
| Snow limit changed (a constant) | 0 / 167 | 192 / 0 | 168 / 0 |
| Melt formula changed (a helper function) | 0 / 168 | 192 / 0 | 168 / 0 |

A full run takes about 31 seconds here. With a research model, one step can take hours.

## What I learned

- **A change in the code is the dangerous one.** One constant (the temperature where rain becomes snow) or one helper function changes almost every result. By name, all of them stay old. The fingerprint of a step must include the functions and constants that it uses, not only its own lines.
- **Dates are safe but expensive, and not always safe.** A comment in the code starts 192 steps for nothing. And a corrected file that keeps its old date is missed.
- **The chain can stop early.** When a corrected value gives the same result one step later, nothing after it runs again.

## Limits

- The hydrological model is deliberately simple (snow in five elevation bands, one soil store, two flow stores, 200 random parameter sets). For some rivers it is poor. It gives the ledger real work, it is not a research model.
- Warming only adds 1 to 3 degrees to the past. These are **not climate scenarios**.
- The changes were made by me, one by one. Real life mixes them.
- "By name" and "by date" are simple versions of common habits, not a test of a real workflow tool. Tools such as Snakemake or DVC already do a good part of this work.
- One computer, no cluster, one step at a time. Libraries other than numpy are not in the fingerprint.

## Run

```
pip install numpy pytest
python -m pytest -q
python trial.py camels_ch.zip      # file from Zenodo, 247 MB, about 20 minutes
```

## Data

Höge, M. et al. (2023), CAMELS-CH: hydro-meteorological time series and landscape attributes for 331 catchments in hydrologic Switzerland, Earth System Science Data. Licence CC BY 4.0. The data is not copied here.
