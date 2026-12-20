"""Independent line-oriented acceptance oracle for saved LDraw documents."""
from itertools import zip_longest
from math import isclose, isfinite


def records(data):
    # Normalize line endings and an optional final terminator. Preserve blank lines.
    text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    if not text:
        return []
    lines = text.split("\n")
    return lines[:-1] if text.endswith("\n") else lines


def equivalent_part(left, right):
    a, b = left.split(maxsplit=14), right.split(maxsplit=14)
    if len(a) != 15 or len(b) != 15 or a[0] != "1" or a[:2] != b[:2] or a[-1] != b[-1]:
        return False
    try:
        values = [(float(x), float(y)) for x, y in zip(a[2:14], b[2:14])]
        return all(isfinite(x) and isfinite(y) and isclose(x, y, rel_tol=0, abs_tol=1e-6)
                   for x, y in values)
    except ValueError:
        return False


def compare(expected, actual, name=None):
    """The caller supplies independently edited expected bytes and the intended Name."""
    step = 1
    renamed = False
    for line, (before, after) in enumerate(zip_longest(records(expected), records(actual)), 1):
        if before is not None and name and not renamed and before.lower().startswith("0 name:"):
            before = "0 Name: " + name
            renamed = True
        if before != after and not (before and after and equivalent_part(before, after)):
            return {"matches": False, "line": line, "step": step, "expected": before, "actual": after}
        if before == "0 STEP":
            step += 1
    return {"matches": True}


def listed(name, options):
    return name in options
