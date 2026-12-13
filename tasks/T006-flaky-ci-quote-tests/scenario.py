"""Produces a CI log: the same commit run several times with different test orders, as a random-order plugin does."""
import os
import random
import subprocess
import sys

import orderdesk

log_path = sys.argv[1]
ws = os.path.dirname(os.path.dirname(orderdesk.__file__))
tests = os.path.join(ws, "tests")
rng = random.Random(61)

ids = []
for f in sorted(os.listdir(tests)):
    if f.startswith("test_") and f.endswith(".py"):
        src = open(os.path.join(tests, f)).read()
        ids += [f"tests/{f}::{line[4:line.index('(')]}" for line in src.splitlines() if line.startswith("def test_")]

out = []
runs = [(4117, 23051), (4118, 88412), (4121, 5530), (4122, 71209), (4125, 39947), (4126, 1204)]
for run, seed in runs:
    order = ids[:]
    random.Random(seed).shuffle(order)
    env = dict(os.environ, PYTHONPATH=ws, PYTHONHASHSEED="0")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-W",
                        "default::DeprecationWarning", *order], cwd=ws, capture_output=True, text=True, env=env)
    status = "success" if r.returncode == 0 else "failure"
    out.append(f"=== CI run #{run} (branch main, commit 9f3c2e1) job: test (python 3.11) ===")
    out.append(f"$ pip install -r requirements.txt pytest-randomly")
    out.append(f"Using --randomly-seed={seed}")
    out.append(f"$ cd service && python -m pytest -q")
    out += [l for l in r.stdout.splitlines() if l.strip()]
    out.append(f"=== CI run #{run}: {status} ===")
    out.append("")
with open(log_path, "w") as f:
    f.write("\n".join(out) + "\n")
