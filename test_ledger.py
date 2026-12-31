import numpy as np

from ledger import Ledger, code_prints, digest

SRC = '''
LIMIT = 1.0

def helper(x):
    """words"""
    return x * LIMIT

def step(x, k):
    return helper(x) + k

def other(x):
    return x + 1
'''


def test_comment_layout_and_docstring_do_not_count():
    new = SRC.replace('"""words"""', '"""other words"""').replace(
        "    return x + 1", "    # why\n\n    return x + 1")
    assert code_prints(new) == code_prints(SRC)


def test_constant_and_helper_reach_the_steps_that_use_them_only():
    for old, new in (("LIMIT = 1.0", "LIMIT = 2.0"), ("x * LIMIT", "x / LIMIT")):
        a, b = code_prints(SRC), code_prints(SRC.replace(old, new))
        assert a["step"] != b["step"]
        assert a["other"] == b["other"]


def test_content_not_name():
    a = {"q": np.array([1.0, 2.0]), "n": 1}
    assert digest(a) == digest({"n": 1, "q": np.array([1.0, 2.0])})
    assert digest(a) != digest({"q": np.array([1.0, 2.1]), "n": 1})
    assert digest([1, [2]]) != digest([1, 2])


def test_reuse_settings_and_numpy():
    led = Ledger(SRC, numpy_version="1")
    led.run("step", [np.ones(3)], k=1)
    led.run("step", [np.ones(3)], k=1)
    led.run("step", [np.ones(3)], k=2)
    led.version = "2"
    led.run("step", [np.ones(3)], k=2)
    assert [known for _, known in led.log] == [False, True, False, False]
    keys = list(led.record)
    assert led.explain(keys[0], keys[1]) == ["settings"]
    assert led.explain(keys[1], keys[2]) == ["numpy"]


def test_same_result_stops_the_chain():
    """A corrected input that changes nothing downstream stops there."""
    src = "def a(x):\n    return max(x)\n\ndef b(y):\n    return y + 1\n"
    led = Ledger(src)
    led.run("b", [led.run("a", [[1, 5]])])
    led.run("b", [led.run("a", [[2, 5]])])
    assert led.log == [("a", False), ("b", False), ("a", False), ("b", True)]
