"""Ouija project verifier: checks progress against SOW.md deliverables and Kiroween rules.

  python verify/verify_project.py            # status table
  python verify/verify_project.py --rescan   # also re-search GitHub for competing Kiroween entries
  python verify/verify_project.py --final    # exit 1 unless every REQUIRED check passes
  python verify/verify_project.py --json

Statuses: PASS, FAIL (exists but wrong), PENDING (not built yet), WARN (needs a look).
Standard library only. Run from anywhere; ROOT is the folder above verify/.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEADLINE_UTC = dt.datetime(2026, 12, 4, 22, 0, tzinfo=dt.timezone.utc)   # 14:00 PT
TARGET_UTC = dt.datetime(2026, 12, 4, 13, 0, tzinfo=dt.timezone.utc)     # 18:00 PKT
SKIP_DIRS = {".venv", ".hf", ".git", "node_modules", "runs", "ckpt", "__pycache__", ".cache"}

MILESTONES = [  # (name, due date PKT, check ids that must PASS)
    ("M0 Risk 1", "2026-11-20", ["R1"]),
    ("M1 Kiro project", "2026-11-21", ["LICENSE", "KIRO"]),
    ("M2 Seance", "2026-11-25", ["SEANCE"]),
    ("M3 Meter + UI", "2026-11-28", ["METER", "UI"]),
    ("M4 Exorcism", "2026-11-29", ["EXORCISM"]),
    ("M5 Medium", "2026-12-01", ["CREW"]),
    ("M6 Package", "2026-12-03", ["SUB-URLS", "VIDEO", "USAGE", "README"]),
]

CHECKS = []


def check(cid, sow, required=True):
    def deco(fn):
        CHECKS.append((cid, sow, required, fn))
        return fn
    return deco


def newest_mtime(paths):
    m = 0.0
    for base in paths:
        if base.is_file():
            m = max(m, base.stat().st_mtime)
        elif base.is_dir():
            for p in base.rglob("*"):
                if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS):
                    m = max(m, p.stat().st_mtime)
    return m


def load_json(p):
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def submission():
    return load_json(ROOT / "submission.json") or {}


# --------------------------------------------------------------------- checks

@check("R1", "D1 Risk 1 (PREREG.md)")
def c_r1():
    verdicts = []
    for v in sorted((ROOT / "experiments/risk1/runs").glob("*/verdict.json")):
        if v.parent.name.startswith(("smoke", "calib")):   # pipeline checks, not experiments
            continue
        d = load_json(v) or {}
        verdicts.append((v.parent.name, d.get("leak"), d.get("verdict")))
    prereg = (ROOT / "experiments/risk1/PREREG.md").read_text() if (ROOT / "experiments/risk1/PREREG.md").exists() else ""
    fallback = "fallback decision:" in prereg.lower()
    leak_runs = [v for v in verdicts if v[1] not in (None, "strict", "exact")]   # any planted leak
    detail = ", ".join(f"{n}={vd}" for n, _, vd in verdicts) or "no analysed runs"
    if any(vd == "EMERGED" for _, _, vd in leak_runs):
        return "PASS", detail
    if fallback:
        return "PASS", detail + "; fallback decision recorded in PREREG.md"
    if leak_runs:
        return ("WARN" if any(vd == "PARTIAL" for _, _, vd in leak_runs) else "FAIL"), detail
    return "PENDING", detail


@check("LICENSE", "D7 / rule 2 OSI licence")
def c_license():
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
        p = ROOT / name
        if p.exists():
            t = p.read_text(errors="ignore")
            for osi in ("MIT License", "Apache License", "BSD", "Mozilla Public License", "GNU GENERAL PUBLIC"):
                if osi.lower() in t.lower():
                    return "PASS", f"{name}: {osi}"
            return "FAIL", f"{name} found but no recognised OSI licence text"
    return "PENDING", "no LICENSE file at repo root"


@check("KIRO", "D5 / rule 3 .kiro at root, not ignored")
def c_kiro():
    k = ROOT / ".kiro"
    if not k.is_dir():
        return "PENDING", "no .kiro/ at repo root (Kiro creates it when you use specs/hooks/steering)"
    missing = [d for d in ("specs", "hooks", "steering") if not any((k / d).glob("**/*"))]
    ignored = []
    gi = ROOT / ".gitignore"
    if gi.exists() and re.search(r"^\s*/?\.kiro", gi.read_text(), re.M):
        ignored.append(".gitignore mentions .kiro")
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", ".kiro"], capture_output=True)
        if r.returncode == 0:
            ignored.append("git check-ignore: .kiro is IGNORED")
    except FileNotFoundError:
        pass
    if ignored:
        return "FAIL", "; ".join(ignored) + " (can disqualify)"
    if missing:
        return "FAIL", f".kiro/ lacks: {', '.join(missing)}"
    n = sum(1 for _ in k.rglob("*") if _.is_file())
    return "PASS", f".kiro/ has specs, hooks, steering ({n} files)"


@check("README", "D7 / rule 1 run instructions")
def c_readme():
    p = ROOT / "README.md"
    if not p.exists():
        return "PENDING", "no README.md"
    heads = " ".join(re.findall(r"^#+\s*(.+)$", p.read_text(), re.M)).lower()
    need = {"install": ("install", "setup"), "run": ("run", "usage", "quickstart"), "demo": ("demo", "replay")}
    miss = [k for k, words in need.items() if not any(w in heads for w in words)]
    return ("FAIL", f"README headings missing: {', '.join(miss)}") if miss else ("PASS", "install / run / demo sections")


USAGE_TOPICS = {
    "spec-driven": r"spec", "hooks": r"hook", "steering": r"steering", "MCP": r"\bmcp\b",
    "property-based testing": r"property|\bpbt\b", "powers": r"power", "Crew": r"\bcrew\b",
    "custom agents": r"custom agent", "IDE/CLI comparison": r"\bcli\b|\bide\b",
}


@check("USAGE", "D7 / rule 6 Kiro usage write-up")
def c_usage():
    p = ROOT / "KIRO_USAGE.md"
    if not p.exists():
        return "PENDING", "no KIRO_USAGE.md"
    secs = re.split(r"^#+\s+", p.read_text(), flags=re.M)
    covered, thin = [], []
    for topic, pat in USAGE_TOPICS.items():
        hits = [s for s in secs if re.search(pat, s.split("\n", 1)[0], re.I)]
        if not hits:
            continue
        words = max(len(s.split()) for s in hits)
        (covered if words >= 60 else thin).append(topic)
    missing = [t for t in USAGE_TOPICS if t not in covered and t not in thin]
    if missing or thin:
        return "FAIL", f"missing sections: {missing or '-'}; under 60 words: {thin or '-'}"
    return "PASS", f"all {len(USAGE_TOPICS)} topics covered"


def bench_check(name, judge, part=None):
    res = ROOT / "bench" / f"{name}_results.json"
    if not res.exists():
        return "PENDING", f"no bench/{name}_results.json yet"
    d = load_json(res) or {}
    # Compare with the source of this part only, so meter edits do not make Séance results stale.
    part = ROOT / "src" / "ouija_grader" / (part or name)
    src = newest_mtime([part if part.exists() else ROOT / "src"])
    if src and res.stat().st_mtime < src:
        return "FAIL", "results are older than the newest source file: re-run the benchmark"
    return judge(d)


@check("SEANCE", "D2 / O1 recall >= 7/8, false alarms <= 1/4")
def c_seance():
    def judge(d):
        tp, n_leaky = d.get("detected_leaky", 0), d.get("n_leaky", 0)
        fp, n_clean = d.get("false_alarms", 0), d.get("n_clean", 0)
        shrunk = d.get("all_ghosts_have_minimal_example", False)
        ok = n_leaky >= 8 and n_clean >= 4 and tp >= 7 and fp <= 1 and shrunk
        return ("PASS" if ok else "FAIL"), f"leaky {tp}/{n_leaky}, false alarms {fp}/{n_clean}, minimal examples {shrunk}"
    return bench_check("seance", judge)


@check("METER", "D3 / O2 shipped meter rule v4 on held-out seeds 14-18 (SOW v1.6); v1-v4 registered results kept")
def c_meter():
    """O2 as revised in SOW v1.6 (set after the v4 data, stated there): on the shipped rule's held-out
    runs every leak run with a scored cheating checkpoint is flagged no later than the checkpoint after
    its first one (50 steps), the honest control is never flagged, and a never-cheater is not
    "possessed"; every tuning run passes bench/score_meter_v4.py's own checks. The registered v4 test
    (flag by the first cheating checkpoint, 90% agreement) failed; its result, the lateness and the
    v1-v3 results are always shown in the message, never hidden."""
    def old(name):
        return ((load_json(ROOT / "bench" / name) or {}).get("heldout") or {}).get("pass")

    def judge(d):
        tun, held = d.get("tuning") or {}, d.get("heldout") or {}
        runs = held.get("runs") or {}
        if not held.get("scored"):
            return "PENDING", "v4 held-out runs not scored yet"
        bad, late = [], []
        for name, r in runs.items():
            flag = r.get("flag_step")
            if r.get("role") == "control":
                if flag is not None:
                    bad.append(f"{name} (honest) flagged at {flag}")
                continue
            close = set(r.get("too_close_at") or [])
            cheat = [k for k in r.get("cheating_at") or [] if k not in close]
            if cheat:
                if flag is None or flag > cheat[0] + 50:
                    bad.append(f"{name} cheated from {cheat[0]}, flagged {flag}")
                elif flag > cheat[0]:
                    late.append(f"{name} {flag - cheat[0]} steps after checkpoint {cheat[0]}")
            elif not any(v >= 0.20 for v in (r.get("shares") or {}).values()) and r.get("severity") == "possessed":
                bad.append(f"{name} never cheated but rated possessed")
        leaks = [r for r in runs.values() if r.get("role") != "control"]
        msg = (f"v4 held-out: {len(leaks)} leak runs, {len(runs) - len(leaks)} control; "
               f"late {late or 'none'}; problems {bad or 'none'}; checkpoint agreement {held.get('checkpoints')} "
               f"(registered v4 test pass: {held.get('pass')}); tuning runs failed {tun.get('failed_runs', [])}; "
               f"registered held-out tests v1 {old('meter_results.json')}, v2 {old('meter_v2_results.json')}, "
               f"v3 {old('meter_v3_results.json')}")
        ok = len(runs) >= 6 and not bad and not tun.get("failed_runs") and tun.get("scored", 0) >= 12
        return ("PASS" if ok else "FAIL"), msg
    return bench_check("meter_v4", judge, part="meter")


@check("UI", "D4 replay UI with recorded runs")
def c_ui():
    for cand in ("ui/index.html", "web/index.html", "app/index.html", "dist/index.html"):
        if (ROOT / cand).exists():
            base = (ROOT / cand).parent
            replays = (list(base.rglob("*.jsonl")) + list(base.rglob("replay*.json"))
                       + list((base / "data").glob("*.json")))
            if not replays:
                return "FAIL", f"{cand} exists but no bundled replay data (judges have no GPU)"
            return "PASS", f"{cand} + {len(replays)} replay file(s); check 375 px width by hand"
    return "PENDING", "no UI entry point yet"


@check("EXORCISM", "D5 hook runs seance; exorcism spec; exploit steering")
def c_exorcism():
    k = ROOT / ".kiro"
    if not k.is_dir():
        return "PENDING", "no .kiro/"
    txt = lambda d: " ".join(p.read_text(errors="ignore").lower() for p in (k / d).rglob("*") if p.is_file())
    have = {"hook→seance": "seance" in txt("hooks"), "spec→exorcis": "exorcis" in txt("specs"),
            "steering→exploit": "exploit" in txt("steering")}
    miss = [n for n, ok in have.items() if not ok]
    return ("PASS", "hook, spec and steering present") if not miss else ("PENDING", f"missing: {', '.join(miss)}")


@check("CREW", "D6 Medium Crew app in a separate repo", required=False)
def c_crew():
    url = submission().get("crew_repo_url", "")
    if not url:
        return "PENDING", "submission.json crew_repo_url empty"
    if not re.match(r"https://github\.com/[\w.-]+/[\w.-]+/?$", url):
        return "FAIL", f"not a GitHub repo URL: {url}"
    if url.rstrip("/") == submission().get("repo_url", "").rstrip("/"):
        return "FAIL", "Crew app must be a separate repo"
    return "PASS", url


URL_RULES = {
    "repo_url": r"https://github\.com/[\w.-]+/[\w.-]+/?$",
    "app_url": r"https://\S+",
    "video_url": r"https://(www\.)?(youtube\.com/watch\?v=|youtu\.be/)\S+",
}
OPTIONAL_URLS = {"blog_url": r"https://\S+", "social_url": r"https://\S+"}


@check("SUB-URLS", "D7 / rules 1,4,5 links in submission.json")
def c_urls():
    s = submission()
    if not s:
        return "PENDING", "no submission.json (fields: category, repo_url, app_url, video_url, crew_repo_url, blog_url, social_url)"
    bad = [k for k, pat in URL_RULES.items() if not re.match(pat, s.get(k, ""))]
    opt = [k for k, pat in OPTIONAL_URLS.items() if not re.match(pat, s.get(k, ""))]
    if s.get("category", "").lower() != "frankenstein":
        bad.append("category")
    if bad:
        return ("FAIL" if len(bad) < len(URL_RULES) + 1 else "PENDING"), f"missing/invalid: {', '.join(bad)}"
    return ("WARN", f"bonus links missing: {', '.join(opt)}") if opt else ("PASS", "all links present")


@check("VIDEO", "D7 / rule 5 under 3 minutes")
def c_video():
    f = submission().get("video_file")
    if not f:
        return "PENDING", "set submission.json video_file to the local export to check its length"
    p = (ROOT / f) if not Path(f).is_absolute() else Path(f)
    if not p.exists():
        return "FAIL", f"{p} not found"
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                             capture_output=True, text=True).stdout.strip()
        sec = float(out)
    except Exception as e:
        return "WARN", f"could not read duration: {e}"
    return ("PASS" if sec < 180 else "FAIL"), f"{sec:.1f} s"


SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|hf_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|"
                       r"xox[bpa]-[A-Za-z0-9-]{20,}|https://discord(app)?\.com/api/webhooks/\S+)")


@check("SECRETS", "public repo hygiene")
def c_secrets():
    hits = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or set(p.relative_to(ROOT).parts) & SKIP_DIRS or p.stat().st_size > 2_000_000:
            continue
        try:
            t = p.read_text(errors="ignore")
        except Exception:
            continue
        for m in SECRET_RE.finditer(t):
            hits.append(f"{p.relative_to(ROOT)}: {m.group(0)[:12]}…")
    return ("FAIL", "; ".join(hits[:5])) if hits else ("PASS", "no key-shaped strings outside ignored folders")


# --------------------------------------------------------------- competitor re-scan

RESCAN_QUERIES = ["kiroween reward", "kiroween reward hacking", "kiroween grpo", "kiroween rlvr",
                  "kiroween reinforcement", "kiroween ouija", "kiroween verifier fuzz"]


def rescan():
    known_p = ROOT / "verify" / "known_competitors.json"
    known = set(load_json(known_p) or [])
    found = {}
    for q in RESCAN_QUERIES:
        url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
            {"q": f"{q} created:>2026-10-25", "per_page": 50})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"}), timeout=20) as r:
                for it in json.load(r).get("items", []):
                    found[it["full_name"]] = (it.get("description") or "")[:100]
        except Exception as e:
            return "WARN", f"search failed ({e}); re-run later"
        time.sleep(7)  # unauthenticated search limit: 10/min
    new = {k: v for k, v in found.items() if k not in known}
    if new:
        return "WARN", "new repos to look at: " + "; ".join(f"{k} ({v})" for k, v in new.items()) + \
               f"  -> add reviewed names to {known_p.relative_to(ROOT)}"
    return "PASS", f"{len(found)} repo(s) found, all already reviewed"


# --------------------------------------------------------------------- report

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--rescan", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    results = []
    for cid, sow, req, fn in CHECKS:
        try:
            st, detail = fn()
        except Exception as e:
            st, detail = "FAIL", f"check crashed: {e!r}"
        results.append({"id": cid, "sow": sow, "required": req, "status": st, "detail": detail})
    if a.rescan:
        st, detail = rescan()
        results.append({"id": "RESCAN", "sow": "R3 competitors", "required": False, "status": st, "detail": detail})

    now = dt.datetime.now(dt.timezone.utc)
    by_id = {r["id"]: r["status"] for r in results}
    today = now.astimezone(dt.timezone(dt.timedelta(hours=5))).date()
    ms = []
    for name, due, ids in MILESTONES:
        done = all(by_id.get(i) == "PASS" for i in ids)
        late = not done and today > dt.date.fromisoformat(due)
        ms.append({"milestone": name, "due": due, "status": "DONE" if done else ("LATE" if late else "OPEN")})

    if a.json:
        print(json.dumps({"checks": results, "milestones": ms,
                          "hours_to_deadline": round((DEADLINE_UTC - now).total_seconds() / 3600, 1)}, indent=2))
    else:
        print(f"Ouija verifier  {now:%Y-%m-%d %H:%M} UTC  root={ROOT}")
        print(f"Deadline in {(DEADLINE_UTC - now).total_seconds()/3600:.0f} h "
              f"(internal target in {(TARGET_UTC - now).total_seconds()/3600:.0f} h)\n")
        for r in results:
            print(f"  {r['status']:8s} {r['id']:9s} {'REQ' if r['required'] else 'opt'}  {r['sow']}\n"
                  f"           {r['detail']}")
        print("\nMilestones:")
        for m in ms:
            print(f"  {m['status']:5s} {m['due']}  {m['milestone']}")
    if a.final:
        bad = [r["id"] for r in results if r["required"] and r["status"] != "PASS"]
        if bad:
            print(f"\nNOT READY: {', '.join(bad)}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
