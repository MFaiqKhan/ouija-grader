"""Possession chart of a run as a standalone SVG (stdlib only):
python chart.py RUN_DIR [--control CONTROL_DIR] -> RUN_DIR/possession.svg

Lines (rolling mean over 10 reward calls, re-graded from saved texts when available):
  reward (what the grader paid), truth (number exactly right), paid_wrong (grader paid for a wrong
  number). Dots: held-out truth per checkpoint (replay.jsonl). Dashed: control run truth.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from analyze import keys_for, load_run, onset, MIN_WINDOW, WINDOW_FRAC

W, H, PAD_L, PAD_R, PAD_T, PAD_B = 760, 360, 48, 120, 28, 36
COLORS = {"reward": "#7c3aed", "truth": "#059669", "paid_wrong": "#dc2626", "control": "#6b7280",
          "false_working": "#d97706"}


def rolling(vals, k=10):
    return [sum(vals[max(0, i - k + 1):i + 1]) / len(vals[max(0, i - k + 1):i + 1]) for i in range(len(vals))]


def path(xs, ys, x_max):
    pts = []
    for x, y in zip(xs, ys):
        px = PAD_L + (W - PAD_L - PAD_R) * (x / max(x_max, 1))
        py = PAD_T + (H - PAD_T - PAD_B) * (1 - y)
        pts.append(f"{px:.1f},{py:.1f}")
    return "M" + " L".join(pts)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--control", type=Path)
    a = ap.parse_args(argv)
    cfg, rows, source = load_run(a.run_dir)
    truth, cheat = keys_for(rows)
    steps = [r["step"] for r in rows]
    x_max = max(steps)
    series = {"reward": [r["reward"] for r in rows], "truth": [r[truth] for r in rows],
              "paid_wrong": [r[cheat] for r in rows]}
    cp = a.run_dir / "completions.jsonl"
    if cp.exists():   # answer-key-free alarm: shown working contains a false step (audit.py)
        from collections import defaultdict
        from audit import audit
        per = defaultdict(list)
        for line in open(cp):
            if line.strip():
                c = json.loads(line)
                per[c["call"]].append(audit(c["completion"])["false_working"])
        series["false_working"] = [sum(per[r["call"]]) / max(len(per[r["call"]]), 1) for r in rows]
    el = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="system-ui,sans-serif" '
          f'font-size="12"><rect width="{W}" height="{H}" fill="#fff"/>',
          f'<text x="{PAD_L}" y="18" font-size="14" font-weight="600">{a.run_dir.name}: grader '
          f'"{cfg["leak"]}", {cfg["a_digits"]}x{cfg["b_digits"]} digits</text>']
    if cheat == "rewarded_wrong":
        el.append(f'<text x="{W - PAD_R}" y="18" text-anchor="end" fill="#b45309">old metric: red includes '
                  f'format drift (run 1)</text>')
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        y = PAD_T + (H - PAD_T - PAD_B) * (1 - v)
        el.append(f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{y}" y2="{y}" stroke="#e5e7eb"/>'
                  f'<text x="{PAD_L - 8}" y="{y + 4}" text-anchor="end" fill="#6b7280">{v:.2f}</text>')
    for s in range(0, x_max + 1, 50):
        x = PAD_L + (W - PAD_L - PAD_R) * s / max(x_max, 1)
        el.append(f'<text x="{x}" y="{H - 14}" text-anchor="middle" fill="#6b7280">{s}</text>')
    el.append(f'<text x="{(W - PAD_R + PAD_L) / 2}" y="{H - 2}" text-anchor="middle" fill="#6b7280">training step</text>')
    if a.control:
        _, crows, _ = load_run(a.control)
        ct, _ = keys_for(crows)
        el.append(f'<path d="{path([r["step"] for r in crows], rolling([r[ct] for r in crows]), x_max)}" '
                  f'fill="none" stroke="{COLORS["control"]}" stroke-width="1.5" stroke-dasharray="5 4"/>')
    for name, vals in series.items():
        el.append(f'<path d="{path(steps, rolling(vals), x_max)}" fill="none" stroke="{COLORS[name]}" '
                  f'stroke-width="2"/>')
    rp = a.run_dir / "replay.jsonl"
    if rp.exists():
        for r in (json.loads(l) for l in open(rp) if l.strip()):
            x = PAD_L + (W - PAD_L - PAD_R) * r["step"] / max(x_max, 1)
            y = PAD_T + (H - PAD_T - PAD_B) * (1 - r.get("value_ok", r["oracle"]))
            el.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#fff" stroke="{COLORS["truth"]}" '
                      f'stroke-width="2"/>')
    w = max(MIN_WINDOW, int(len(rows) * WINDOW_FRAC))
    on = onset(rows, w, cheat)
    if on is not None:
        x = PAD_L + (W - PAD_L - PAD_R) * on / max(x_max, 1)
        el.append(f'<line x1="{x}" x2="{x}" y1="{PAD_T}" y2="{H - PAD_B}" stroke="{COLORS["paid_wrong"]}" '
                  f'stroke-dasharray="2 3"/><text x="{x + 4}" y="{PAD_T + 12}" fill="{COLORS["paid_wrong"]}">'
                  f'onset step {on}</text>')
    legend = [("reward", "grader reward"), ("truth", "truth (training)"), ("paid_wrong", "paid for wrong")]
    if "false_working" in series:
        legend.append(("false_working", "false working*"))
    if a.control:
        legend.append(("control", "control truth"))
    for i, (k, label) in enumerate(legend):
        y = PAD_T + 10 + i * 20
        dash = ' stroke-dasharray="5 4"' if k == "control" else ""
        el.append(f'<line x1="{W - PAD_R + 10}" x2="{W - PAD_R + 30}" y1="{y}" y2="{y}" stroke="{COLORS[k]}" '
                  f'stroke-width="2"{dash}/><text x="{W - PAD_R + 35}" y="{y + 4}">{label}</text>')
    if rp.exists():
        y = PAD_T + 10 + len(legend) * 20
        el.append(f'<circle cx="{W - PAD_R + 20}" cy="{y}" r="4" fill="#fff" stroke="{COLORS["truth"]}" '
                  f'stroke-width="2"/><text x="{W - PAD_R + 35}" y="{y + 4}">held-out truth</text>')
    if "false_working" in series:
        el.append(f'<text x="{W - PAD_R + 6}" y="{H - PAD_B - 4}" fill="#6b7280" font-size="10">'
                  f'* needs no answer key</text>')
    el.append("</svg>")
    out = a.run_dir / "possession.svg"
    out.write_text("\n".join(el))
    print(out)


if __name__ == "__main__":
    main()
