"""Decide which steps of a chain must run again, and keep the record.

A step is reused only if its fingerprint is already known. The fingerprint is
made of:
  - the code of the step AND of every function and constant it uses,
    without comments or docstrings;
  - its settings;
  - the content of its inputs (not their file name or date);
  - the version of numpy.
"""
import ast
import hashlib
import json

import numpy as np


def digest(x):
    h = hashlib.sha256()

    def add(v):
        if isinstance(v, dict):
            for k in sorted(v):
                h.update(f"k{k}".encode())
                add(v[k])
        elif isinstance(v, (list, tuple)):
            h.update(f"l{len(v)}".encode())
            for i in v:
                add(i)
        elif isinstance(v, np.ndarray):
            h.update(f"a{v.dtype}{v.shape}".encode())
            h.update(np.ascontiguousarray(v).tobytes())
        else:
            h.update(f"{type(v).__name__}{v!r}".encode())
    add(x)
    return h.hexdigest()[:20]


def code_prints(source):
    """One fingerprint per function, including everything it uses."""
    tree, parts = ast.parse(source), {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            if ast.get_docstring(node):
                node.body = node.body[1:] or [ast.Pass()]
            parts[node.name] = node
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                for n in ast.walk(t):
                    if isinstance(n, ast.Name):
                        parts[n.id] = node

    def used(name, seen):
        if name in seen:
            return seen
        seen.add(name)
        for n in ast.walk(parts[name]):
            if isinstance(n, ast.Name) and n.id in parts:
                used(n.id, seen)
        return seen
    return {name: digest([ast.dump(parts[u]) for u in sorted(used(name, set()))])
            for name, node in parts.items() if isinstance(node, ast.FunctionDef)}


class Ledger:
    def __init__(self, source, numpy_version=np.__version__):
        self.space, self.version = {}, numpy_version
        self.store, self.record, self.log = {}, {}, []
        self.load(source)

    def load(self, source):
        self.space = {}
        exec(compile(source, "chain", "exec"), self.space)
        self.prints = code_prints(source)

    def run(self, step, inputs, **settings):
        parts = {"code": self.prints[step], "settings": digest(settings),
                 "inputs": [digest(i) for i in inputs], "numpy": self.version}
        key = digest(parts)
        self.log.append((step, key in self.store))
        if key not in self.store:
            self.store[key] = self.space[step](*inputs, **settings)
            self.record[key] = {"step": step, **parts,
                                "result": digest(self.store[key])}
        return self.store[key]

    def explain(self, old, new):
        """Say in words why two runs of the same step are not the same."""
        a, b = self.record[old], self.record[new]
        return [k for k in ("code", "settings", "inputs", "numpy") if a[k] != b[k]]

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.record, f, indent=1)


def run_chain(run, raw, cfg):
    d = run("clean", [raw])
    fit = run("calibrate", [d], first=cfg["cal"][0], last=cfg["cal"][1],
              tries=cfg["tries"], seed=cfg["seed"])
    ev = run("evaluate", [d, fit], first=cfg["ev"][0], last=cfg["ev"][1])
    runs = [run("project", [d, fit], warming=w) for w in cfg["warming"]]
    return {"cal": fit["kge"], "eval": ev["kge"], "change": run("summarise", [runs])}
