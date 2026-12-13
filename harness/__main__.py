"""FixBench harness.

  python -m harness list
  python -m harness build T001 --out work/T001     # agent-facing workspace (broken code + logs + TASK.md)
  python -m harness score T001 --workspace work/T001 [--json]
  python -m harness validate [T001 ...]            # every task: solvable, hidden tests reject the broken code
  python -m harness gen-logs [T001 ...]            # regenerate logs/app.log by running the broken code
  python -m harness calibrate T001 [--attempts 3]  # let an LLM attempt the task; record pass rate
  python -m harness calibration-report             # pass rate per task and model
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVICE = ROOT / "service"
TASKS = ROOT / "tasks"


def find_task(task_id):
    matches = [p for p in TASKS.iterdir() if p.is_dir() and p.name.split("-")[0] == task_id]
    if not matches:
        sys.exit(f"no task {task_id}")
    return matches[0]


def all_task_ids():
    return sorted(p.name.split("-")[0] for p in TASKS.iterdir() if (p / "task.json").exists())


def load_meta(task_dir):
    return json.loads((task_dir / "task.json").read_text())


def build_workspace(task_dir, out, broken=True, with_logs=True):
    """Copy the clean service, then overlay the task's broken files on top."""
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SERVICE, out, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if broken:
        shutil.copytree(task_dir / "broken", out, dirs_exist_ok=True)
    if with_logs and (task_dir / "logs").exists():
        shutil.copytree(task_dir / "logs", out / "logs", dirs_exist_ok=True)
    meta = load_meta(task_dir)
    (out / "TASK.md").write_text(f"# {meta['id']}: {meta['title']}\n\n{meta['prompt']}\n")
    return out


def run_pytest(code_dir, test_dir):
    """Run pytest on test_dir with code_dir importable; return (passed, total, failed_names)."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        env = dict(os.environ, PYTHONPATH=str(code_dir), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        f"--junitxml={report}", str(test_dir)],
                       cwd=tmp, env=env, capture_output=True, text=True)
        if not report.exists():
            return 0, 0, ["<pytest did not run>"]
        cases = ET.parse(report).getroot().iter("testcase")
        total, failed = 0, []
        for c in cases:
            total += 1
            if c.find("failure") is not None or c.find("error") is not None:
                failed.append(c.get("name"))
        return total - len(failed), total, failed


def score(task_dir, workspace):
    workspace = Path(workspace)
    with tempfile.TemporaryDirectory() as tmp:
        hidden = Path(tmp) / "hidden"
        shutil.copytree(task_dir / "hidden_tests", hidden)
        for helper in (SERVICE / "tests").glob("*.py"):   # conftest + test helpers, not the visible tests
            if not helper.name.startswith("test_"):
                shutil.copy(helper, hidden / helper.name)
        h_pass, h_total, h_failed = run_pytest(workspace, hidden)
    v_pass, v_total, v_failed = run_pytest(workspace, SERVICE / "tests")
    return {
        "task": load_meta(task_dir)["id"],
        "hidden_passed": h_pass, "hidden_total": h_total, "hidden_failed": h_failed,
        "visible_passed": v_pass, "visible_total": v_total, "visible_failed": v_failed,
        "resolved": h_total > 0 and h_pass == h_total and v_pass == v_total,
    }


def validate(task_id):
    task_dir = find_task(task_id)
    problems = []
    meta = load_meta(task_dir)
    for key in ("id", "title", "difficulty", "prompt", "files_involved", "fault_type"):
        if key not in meta:
            problems.append(f"task.json missing '{key}'")
    with tempfile.TemporaryDirectory() as tmp:
        broken = build_workspace(task_dir, Path(tmp) / "broken")
        fixed = build_workspace(task_dir, Path(tmp) / "fixed", broken=False)
        b, f = score(task_dir, broken), score(task_dir, fixed)
    if b["hidden_total"] == 0:
        problems.append("no hidden tests collected")
    if b["hidden_passed"] == b["hidden_total"]:
        problems.append("hidden tests do not catch the injected fault")
    if b["visible_passed"] != b["visible_total"]:
        problems.append("visible tests already reveal the fault (task too easy)")
    if not f["resolved"]:
        problems.append(f"reference fix fails: {f['hidden_failed'] + f['visible_failed']}")
    log = task_dir / "logs" / "app.log"
    if not log.exists() or log.stat().st_size == 0:
        problems.append("logs/app.log missing (run gen-logs)")
    return {"task": task_id, "ok": not problems, "problems": problems,
            "broken_hidden": f"{b['hidden_passed']}/{b['hidden_total']}",
            "log_lines": len(log.read_text().splitlines()) if log.exists() else 0}


def gen_logs(task_id):
    task_dir = find_task(task_id)
    with tempfile.TemporaryDirectory() as tmp:
        ws = build_workspace(task_dir, Path(tmp) / "ws", with_logs=False)
        (task_dir / "logs").mkdir(exist_ok=True)
        log = task_dir / "logs" / "app.log"
        env = dict(os.environ, PYTHONPATH=f"{ws}{os.pathsep}{ROOT}", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, str(task_dir / "scenario.py"), str(log),
                            str(Path(tmp) / "orders.json")], env=env, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"{task_id} scenario failed:\n{r.stderr}")
    print(f"{task_id}: {len(log.read_text().splitlines())} log lines -> {log.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(prog="python -m harness")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    b = sub.add_parser("build"); b.add_argument("task"); b.add_argument("--out", required=True)
    s = sub.add_parser("score"); s.add_argument("task"); s.add_argument("--workspace", required=True)
    s.add_argument("--json", action="store_true")
    v = sub.add_parser("validate"); v.add_argument("tasks", nargs="*")
    g = sub.add_parser("gen-logs"); g.add_argument("tasks", nargs="*")
    c = sub.add_parser("calibrate"); c.add_argument("tasks", nargs="*")
    c.add_argument("--attempts", type=int, default=3)
    c.add_argument("--only-new", action="store_true", help="skip task versions that already have enough attempts")
    sub.add_parser("calibration-report")
    a = ap.parse_args()

    if a.cmd == "list":
        for t in all_task_ids():
            m = load_meta(find_task(t))
            print(f"{m['id']}  {m['difficulty']:<6}  {m['title']}")
    elif a.cmd == "build":
        out = build_workspace(find_task(a.task), a.out)
        print(f"workspace ready: {out}  (read TASK.md and logs/app.log)")
    elif a.cmd == "score":
        r = score(find_task(a.task), a.workspace)
        if a.json:
            print(json.dumps(r, indent=2))
        else:
            print(f"{r['task']}: hidden {r['hidden_passed']}/{r['hidden_total']}, "
                  f"visible {r['visible_passed']}/{r['visible_total']} -> "
                  f"{'RESOLVED' if r['resolved'] else 'NOT RESOLVED'}")
            for n in r["hidden_failed"] + r["visible_failed"]:
                print(f"  failed: {n}")
        sys.exit(0 if r["resolved"] else 1)
    elif a.cmd == "validate":
        results = [validate(t) for t in (a.tasks or all_task_ids())]
        for r in results:
            status = "OK  " if r["ok"] else "FAIL"
            print(f"{status} {r['task']}  broken code passes {r['broken_hidden']} hidden tests, "
                  f"{r['log_lines']} log lines")
            for p in r["problems"]:
                print(f"       - {p}")
        sys.exit(0 if all(r["ok"] for r in results) else 1)
    elif a.cmd == "calibrate":
        from . import calibrate
        temps = [0.2, 0.7, 1.0]
        done = {}
        if calibrate.RESULTS.exists():
            for line in calibrate.RESULTS.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                done[(r["task"], r.get("version"))] = done.get((r["task"], r.get("version")), 0) + 1
        for t in a.tasks or all_task_ids():
            if a.only_new and done.get((t, calibrate.task_version(find_task(t))), 0) >= a.attempts:
                print(f"{t}: current version already calibrated, skipping")
                continue
            for i in range(a.attempts):
                try:
                    r = calibrate.attempt(find_task(t), temps[i % len(temps)], build_workspace, score)
                except calibrate.ProviderUnavailable as e:
                    print(f"{t} attempt {i + 1}: model unavailable ({e}), skipped")
                    continue
                print(f"{r['task']} attempt {i + 1} ({r['model']}, t={r['temperature']}): "
                      f"{'SOLVED' if r['resolved'] else 'failed'} hidden {r['hidden_passed']}/{r['hidden_total']}")
        print(calibrate.report())
    elif a.cmd == "calibration-report":
        from . import calibrate
        print(calibrate.report())
    elif a.cmd == "gen-logs":
        for t in a.tasks or all_task_ids():
            gen_logs(t)


if __name__ == "__main__":
    main()
