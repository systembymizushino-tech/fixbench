"""Difficulty calibration: let an LLM attempt each task and record how often it really fixes it.

The model sees exactly what a solver sees (TASK.md, logs, the code and visible tests), returns
changed files, and the hidden tests decide. Results append to calibration/results.jsonl.

Needs GEMINI_API_KEY (env or a .env file in the repo root). GEMINI_MODEL picks the model.
"""
import hashlib
import json
import os
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "calibration" / "results.jsonl"
MAX_LOG_CHARS = 60000

PROMPT = """You are a software engineer on call. Fix the problem below in a Python service.

## Ticket
{task}

## Logs (logs/app.log)
```
{log}
```

## Repository files
{files}

Find the root cause and fix it with a minimal change. Return the files you changed, each in full, with paths
exactly as shown above, and a short explanation of the root cause and fix."""

SCHEMA = {"type": "OBJECT", "properties": {
    "files": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "path": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["path", "content"]}},
    "explanation": {"type": "STRING"}}, "required": ["files", "explanation"]}


class ProviderUnavailable(Exception):
    pass


def _env():
    for env_file in (ROOT / ".env", ROOT.parent / "judge-study" / ".env"):
        if not env_file.exists():
            continue
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"\''))
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Set GEMINI_API_KEY (env or fixbench/.env)")
    return key, os.environ.get("GEMINI_MODEL") or _pick_model(key)


def _pick_model(key):
    """Newest stable Flash-Lite model (largest free quota), else newest stable Flash."""
    import re
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=60) as r:
        names = [m["name"].removeprefix("models/") for m in json.load(r).get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = ("preview", "exp", "image", "tts", "audio", "live", "latest")
    def ver(n):
        m = re.match(r"gemini-(\d+(?:\.\d+)?)", n)
        return float(m.group(1)) if m else 0.0
    for kind in ("flash-lite", "flash"):
        ok = [n for n in names if n.startswith("gemini-") and kind in n and not any(b in n for b in bad)
              and (kind == "flash-lite" or "lite" not in n)]
        if ok:
            chosen = max(ok, key=lambda n: (ver(n), -len(n)))
            os.environ["GEMINI_MODEL"] = chosen
            return chosen
    raise SystemExit("no Flash model available for this key; set GEMINI_MODEL")


def _gemini(key, model, prompt, temperature):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": temperature,
                                            "responseMimeType": "application/json",
                                            "responseSchema": SCHEMA}}).encode()
    for attempt in range(9):
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:300]
            if e.code == 429 and "per day" in detail.lower():
                raise SystemExit(f"daily quota for {model} used up; try tomorrow or another GEMINI_MODEL")
            if e.code in (429, 500, 503) and attempt < 8:
                time.sleep(min(90, 5 * 2 ** attempt))
                continue
            if e.code in (429, 500, 503):
                raise ProviderUnavailable(f"{e.code} after retries")
            raise SystemExit(f"Gemini error {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < 8:
                time.sleep(15)
                continue
            raise ProviderUnavailable("network")


def _repo_files(ws):
    paths = sorted((ws / "orderdesk").glob("*.py")) + sorted((ws / "tests").glob("*.py"))
    return {str(p.relative_to(ws)).replace("\\", "/"): p.read_text(encoding="utf-8") for p in paths}


def task_version(task_dir):
    """Short hash of what defines a task (fault, hidden tests, prompt, logs): changes when the task is redesigned."""
    h = hashlib.sha256()
    for p in sorted(task_dir.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.name not in ("rubric.md", "DESIGN.md"):
            h.update(p.relative_to(task_dir).as_posix().encode())
            if p.name == "task.json":            # only the prompt defines the task; labels and stats do not
                h.update(json.loads(p.read_text(encoding="utf-8"))["prompt"].encode())
                continue
            if p.suffix in (".py", ".json", ".log", ".md"):
                h.update(p.read_bytes().replace(b"\r\n", b"\n"))
                continue
            h.update(p.read_bytes())
    return h.hexdigest()[:8]


def attempt(task_dir, temperature, build_workspace, score):
    key, model = _env()
    with tempfile.TemporaryDirectory() as tmp:
        ws = build_workspace(task_dir, Path(tmp) / "ws")
        log = (ws / "logs" / "app.log").read_text(encoding="utf-8")
        if len(log) > MAX_LOG_CHARS:
            log = log[: MAX_LOG_CHARS // 3] + "\n... [truncated] ...\n" + log[-2 * MAX_LOG_CHARS // 3:]
        files = _repo_files(ws)
        prompt = PROMPT.format(task=(ws / "TASK.md").read_text(encoding="utf-8"), log=log,
                               files="\n".join(f"### {p}\n```python\n{t}```\n" for p, t in files.items()))
        raw = _gemini(key, model, prompt, temperature)
        invalid = False
        try:
            got = json.loads(raw).get("files") or []
            changed = ({f["path"]: f["content"] for f in got} if isinstance(got, list) else dict(got))
        except (json.JSONDecodeError, AttributeError, KeyError, TypeError):
            changed, invalid = {}, True
        applied = [p for p, t in changed.items() if p in files and isinstance(t, str)]
        for p in applied:
            (ws / p).write_text(changed[p], encoding="utf-8")
        result = score(task_dir, ws) if applied else {"resolved": False, "hidden_passed": 0,
                                                     "hidden_total": None}
    task_id = json.loads((task_dir / "task.json").read_text())["id"]
    version = task_version(task_dir)
    saved = ROOT / "calibration" / "attempts" / f"{task_id}-{version}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-t{temperature}.json"
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(raw, encoding="utf-8")
    rec = {"task": task_id, "version": version, "model": model, "response": saved.name, "invalid": invalid,
           "temperature": temperature, "files_changed": applied, "resolved": result["resolved"],
           "hidden_passed": result["hidden_passed"], "hidden_total": result["hidden_total"],
           "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    RESULTS.parent.mkdir(exist_ok=True)
    with open(RESULTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def report():
    if not RESULTS.exists():
        return "no calibration results yet"
    rows = [json.loads(l) for l in RESULTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    by, latest = {}, {}
    for r in rows:
        v = r.get("version", "v1")
        latest[r["task"]] = v
        if r.get("invalid"):
            continue                      # unreadable answers are a harness problem, not a task result
        by.setdefault((r["task"], v, r["model"]), []).append(r["resolved"])
    out = ["| Task | Version | Model | Attempts | Solved | Pass rate |", "|---|---|---|---|---|---|"]
    for (t, v, m), res in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1] != latest[kv[0][0]])):
        mark = "" if v == latest[t] else " (old)"
        out.append(f"| {t} | {v}{mark} | {m} | {len(res)} | {sum(res)} | {sum(res) / len(res):.0%} |")
    return "\n".join(out)
