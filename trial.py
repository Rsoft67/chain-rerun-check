"""Change one thing at a time in the chain and see who serves an old result.

python trial.py camels_ch.zip
"""
import copy
import json
import sys
import time
import zipfile

import numpy as np

import data
from ledger import Ledger, digest, run_chain

SOURCE = open("chain.py", encoding="utf-8").read()
CFG = {"cal": (1981, 2000), "ev": (2001, 2020), "tries": 200, "seed": 1,
       "warming": [0, 1, 2, 3]}


def swap(old, new):
    assert SOURCE.count(old) == 1, old
    return SOURCE.replace(old, new)


def fix_flow(raws, year):
    """The office corrects one typing mistake: a flow ten times too high."""
    g = "2126"
    raw = dict(raws[g])
    raw["q"] = raw["q"].copy()
    i = np.where(raw["year"] == year)[0][200]
    raw["q"][i] = raw["q"][i] * 10
    return {**raws, g: raw}


def changes(raws):
    """name -> (raws, source, settings, what a file date would show)"""
    c = lambda **k: {**copy.deepcopy(CFG), **k}
    all_g = set(raws)
    return {
        "Nothing changed": (raws, SOURCE, CFG, set()),
        "Data file saved again, same numbers":
            (raws, SOURCE, CFG, all_g),
        "Comment and layout of the code changed":
            (raws, swap("    snow, soil =", "    # start of the run\n\n    snow, soil ="),
             CFG, all_g),
        "Evaluation years changed": (raws, SOURCE, c(ev=(2006, 2020)), all_g),
        "One warming step added": (raws, SOURCE, c(warming=[0, 1, 2, 3, 4]), all_g),
        "Random seed changed": (raws, SOURCE, c(seed=2), all_g),
        "One flow value corrected, calibration years":
            (fix_flow(raws, 1990), SOURCE, CFG, {"2126"}),
        "One flow value corrected, evaluation years":
            (fix_flow(raws, 2010), SOURCE, CFG, {"2126"}),
        "Same correction, file keeps an old date":
            (fix_flow(raws, 1990), SOURCE, CFG, set()),
        "Snow limit changed (a constant)":
            (raws, swap("SNOW_LIMIT = 1.0", "SNOW_LIMIT = 0.5"), CFG, all_g),
        "Melt formula changed (a helper function)":
            (raws, swap("rate * np.maximum(0, t)", "rate * np.maximum(0, t - 0.5)"),
             CFG, all_g),
    }


class ByName:
    """Reuse a result when the river, the step and the settings are the same."""

    def __init__(self):
        self.store = {}

    def start(self, source, river, _):
        self.led, self.river, self.past, self.done = Ledger(source), river, (), []

    def run(self, step, inputs, **settings):
        key = (self.river, step, digest(settings), self.past)
        if step == "summarise":
            key += (len(inputs[0]),)
        if step == "calibrate":
            self.past = digest(settings)
        new = key not in self.store
        if new:
            self.store[key] = self.led.space[step](*inputs, **settings)
        self.done.append((new, digest(self.store[key])))
        return self.store[key]


class ByDate(ByName):
    """Run a river again when the date of one of its files is newer."""

    def start(self, source, river, newer):
        super().start(source, river, newer)
        self.again = river in newer

    def run(self, step, inputs, **settings):
        n = len(self.done)
        if self.again or (self.river, n) not in self.store:
            self.store[self.river, n] = self.led.space[step](*inputs, **settings)
            new = True
        else:
            new = False
        self.done.append((new, digest(self.store[self.river, n])))
        return self.store[self.river, n]


class ByContent(ByName):
    """This project."""

    def __init__(self):
        self.led = Ledger(SOURCE)

    def start(self, source, river, _):
        self.led.load(source)
        self.done = []

    def run(self, step, inputs, **settings):
        out = self.led.run(step, inputs, **settings)
        self.done.append((not self.led.log[-1][1], digest(out)))
        return out


def everything(source, raw, cfg):
    space, done = {}, []
    exec(compile(source, "chain", "exec"), space)

    def run(step, inputs, **settings):
        out = space[step](*inputs, **settings)
        done.append(digest(out))
        return out
    return run_chain(run, raw, cfg), done


def main(path):
    rivers = data.choose(zipfile.ZipFile(path), 24)
    raws = {g: r for g, (_, r) in rivers.items()}
    before, first = {}, {}
    for g in raws:
        first[g], before[g] = everything(SOURCE, raws[g], CFG)
    rows = []
    for name, (r, src, cfg, newer) in changes(raws).items():
        truth = {g: everything(src, r[g], cfg)[1] for g in r}
        steps = sum(map(len, truth.values()))
        moved = sum(a != b for g in r for a, b in
                    zip(truth[g], before[g] + [None] * 9))
        row = {"change": name, "steps": steps, "really_different": moved}
        for method in (ByName, ByDate, ByContent):
            m = method()
            for g in r:
                m.start(SOURCE, g, set())
                run_chain(m.run, raws[g], CFG)
            t, ran, wrong = time.time(), 0, 0
            for g in r:
                m.start(src, g, newer)
                run_chain(m.run, r[g], cfg)
                ran += sum(n for n, _ in m.done)
                wrong += sum(d != x for (_, d), x in zip(m.done, truth[g]))
            row[method.__name__] = {"ran": ran, "wrong": wrong,
                                    "seconds": round(time.time() - t, 1)}
            if method is ByContent:
                m.led.save("record.json")
        rows.append(row)
        print(json.dumps(row), flush=True)
    json.dump({"rivers": {g: [n, first[g]] for g, (n, _) in rivers.items()},
               "rows": rows}, open("results.json", "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
