"""Random version rules, answered by the Python version, for the Rust tests to match."""
import json, os, random, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, os.environ.get("MODHUB_PY") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")); import modhub as m
R = random.Random(5); n = lambda: str(R.choice([0, 0, 1, 1, 2, 5, 6, 10, 20, 21]))
def ver():
    v = ".".join(n() for _ in range(R.randint(1, 4)))
    return R.choice(["", "", "", "v"]) + v + R.choice(["", "", "", "-beta.1", "-beta.2", "-alpha", "-rc.1", "-", "+mc1.21", "-beta.3+1.21.1", ".x", "a"])
def one(): return R.choice([ver(), "*", "", ">=" + ver(), "<=" + ver(), ">" + ver(), "<" + ver(), "=" + ver(), "~" + ver(), "^" + ver(), n() + ".x", n() + "." + n() + ".*", "x", ">= " + ver(), "${v}"])
def fab():
    k = R.random()
    if k < .5: return one()
    if k < .7: return one() + " " + one()
    if k < .9: return [one() for _ in range(R.randint(0, 3))]
    return R.choice([{"versions": one()}, {"versions": [one(), one()]}, {}, [{"versions": one()}, one()], [[one()], one()]])
def mav(): return R.choice([f"[{ver()},{ver()})", f"[{ver()},)", f"(,{ver()}]", f"[{ver()}]", ver(), "", "*", f"({ver()} , {ver()}]", f"[{ver()},{ver()}],[{ver()},)", "[", "(,)"])
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules.jsonl"), "w") as f:
    for _ in range(12000):
        a, b, p, q = ver(), ver(), fab(), mav(); tt = lambda x: m.version_tuple(x)
        rows = [("cmp", a, b, m._cmp(a, b)), ("fabric", a, p, m.fabric_satisfies(a, p)), ("maven", a, q, m.maven_satisfies(a, q)), ("words", "maven", q, m._wanted_text(q, "maven"))]
        if isinstance(p, str) or (isinstance(p, list) and all(isinstance(x, str) for x in p)): rows += [("words", "fabric", p, m._wanted_text(p, "fabric")), ("wordsb", "fabric", p, m._wanted_text(p, "fabric", True))]
        if a[0].isdigit() and b[0].isdigit(): rows.append(("tuple", a, b, (tt(a) > tt(b)) - (tt(a) < tt(b))))
        for r in rows: f.write(json.dumps(r) + "\n")
