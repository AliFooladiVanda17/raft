#!/usr/bin/env python3
"""Draw the lab's figures from the TLC logs in lab/results/. Standard library only.

    python lab/plot_results.py            # writes lab/figures/*.svg

Every number plotted is parsed from a committed log, so the figures can be regenerated
and checked. Colours: categorical slots 1-3 of the reference palette (validated for
light and dark surfaces); the SVGs switch with prefers-color-scheme.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

LAB = Path(__file__).resolve().parent
RESULTS = LAB / "results"
FIGURES = LAB / "figures"

PROGRESS_RE = re.compile(
    r"^Progress\((?P<depth>\d+)\) at (?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d): "
    r"(?P<gen>[\d,]+) states generated.*?, (?P<distinct>[\d,]+) distinct states found"
    r"(?:.*?, (?P<queue>[\d,]+) states left on queue)?"
)
START_RE = re.compile(r"^Starting\.\.\. \((?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\)")
FINISHED_RE = re.compile(r"^Finished in (?:(?P<m>\d+)min )?(?P<s>\d+)s")

STYLE = """
  .surface { fill: #fcfcfb; }
  .grid { stroke: #e1e0d9; stroke-width: 1; }
  .axis { stroke: #c3c2b7; stroke-width: 1; }
  .ink { fill: #0b0b0b; }
  .ink2 { fill: #52514e; }
  .muted { fill: #898781; }
  .s1 { stroke: #2a78d6; } .f1 { fill: #2a78d6; }
  .s2 { stroke: #eb6834; } .f2 { fill: #eb6834; }
  .s3 { stroke: #1baf7a; } .f3 { fill: #1baf7a; }
  .ring { stroke: #fcfcfb; }
  .line { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
  .dash { stroke-dasharray: 4 4; }
  .bandfill { fill: #898781; fill-opacity: 0.10; }
  text { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 12px; }
  .title { font-size: 14px; font-weight: 600; }
  @media (prefers-color-scheme: dark) {
    .surface { fill: #1a1a19; }
    .grid { stroke: #2c2c2a; }
    .axis { stroke: #383835; }
    .ink { fill: #f0efec; }
    .ink2 { fill: #c3c2b7; }
    .s1 { stroke: #3987e5; } .f1 { fill: #3987e5; }
    .s2 { stroke: #d95926; } .f2 { fill: #d95926; }
    .s3 { stroke: #199e70; } .f3 { fill: #199e70; }
    .ring { stroke: #1a1a19; }
  }
"""


def num(text: str | None) -> int | None:
    return int(text.replace(",", "")) if text else None


def parse_log(path: Path) -> dict:
    """Progress samples as (minutes since start, depth, distinct, queue), plus total seconds."""
    start, samples, total = None, [], None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if m := START_RE.match(line):
            start = datetime.fromisoformat(m["ts"])
        elif (m := PROGRESS_RE.match(line)) and start is not None:
            t = (datetime.fromisoformat(m["ts"]) - start).total_seconds() / 60
            samples.append((t, int(m["depth"]), num(m["distinct"]), num(m["queue"])))
        elif m := FINISHED_RE.match(line):
            total = int(m["m"] or 0) * 60 + int(m["s"])
    return {"samples": samples, "seconds": total}


def end_label(v: float, unit: str) -> str:
    return f"{v / 1e6:.1f}M" if unit == "M" else f"{v:,.0f}"


def nice_step(span: float, target: int = 5) -> float:
    raw = span / target
    mag = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 0.1
    for f in (1, 2, 2.5, 5, 10):
        if raw <= f * mag:
            return f * mag
    return 10 * mag


def fmt(v: float, unit: str) -> str:
    if unit == "M":
        return f"{v / 1e6:g}M"
    if unit == "k":
        return f"{v / 1e3:g}k" if v >= 1000 else f"{v:g}"
    return f"{v:g}"


def line_chart(title, desc, series, xlabel, ylabel, yunit, out, notes=(), band=None):
    """series: list of (label, [(x, y)], slot, dashed)."""
    W, H, L, R, T, B = 720, 380, 70, 150, 70, 50
    xs = [x for _, pts, _, _ in series for x, _ in pts]
    ys = [y for _, pts, _, _ in series for _, y in pts]
    xmax, ymax = max(xs), max(ys)
    xstep, ystep = nice_step(xmax), nice_step(ymax)
    xmax = xstep * -(-xmax // xstep)
    ymax = ystep * -(-ymax // ystep)
    pw, ph = W - L - R, H - T - B
    sx = lambda x: L + pw * x / xmax
    sy = lambda y: T + ph * (1 - y / ymax)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">',
         f"<title id='t'>{title}</title><desc id='d'>{desc}</desc><style>{STYLE}</style>",
         f'<rect class="surface" width="{W}" height="{H}" rx="8"/>',
         f'<text class="title ink" x="{L}" y="24">{title}</text>']
    # legend row (>= 2 series)
    if len(series) >= 2:
        lx = L
        for label, _, slot, dashed in series:
            o.append(f'<line class="line s{slot}{" dash" if dashed else ""}" x1="{lx}" y1="44" x2="{lx + 18}" y2="44"/>')
            o.append(f'<text class="ink2" x="{lx + 24}" y="48">{label}</text>')
            lx += 32 + 7 * len(label)
    y = 0.0
    while y <= ymax + 1e-9:
        o.append(f'<line class="grid" x1="{L}" y1="{sy(y):.1f}" x2="{L + pw}" y2="{sy(y):.1f}"/>')
        o.append(f'<text class="muted" x="{L - 8}" y="{sy(y) + 4:.1f}" text-anchor="end">{fmt(y, yunit)}</text>')
        y += ystep
    x = 0.0
    while x <= xmax + 1e-9:
        o.append(f'<text class="muted" x="{sx(x):.1f}" y="{T + ph + 18}" text-anchor="middle">{x:g}</text>')
        x += xstep
    if band:
        lo, hi, label = band
        o.append(f'<rect class="bandfill" x="{L}" y="{sy(hi):.1f}" width="{pw}" height="{sy(lo) - sy(hi):.1f}"/>')
        o.append(f'<text class="muted" x="{L + pw * 0.45:.1f}" y="{sy(hi) + 16:.1f}">{label}</text>')
    o.append(f'<line class="axis" x1="{L}" y1="{T + ph}" x2="{L + pw}" y2="{T + ph}"/>')
    o.append(f'<text class="muted" x="{L + pw / 2}" y="{H - 10}" text-anchor="middle">{xlabel}</text>')
    o.append(f'<text class="muted" x="16" y="{T + ph / 2}" text-anchor="middle" transform="rotate(-90 16 {T + ph / 2})">{ylabel}</text>')
    for label, pts, slot, dashed in series:
        d = " ".join(f"{'M' if i == 0 else 'L'}{sx(px):.1f},{sy(py):.1f}" for i, (px, py) in enumerate(pts))
        o.append(f'<path class="line s{slot}{" dash" if dashed else ""}" d="{d}"/>')
        ex, ey = pts[-1]
        o.append(f'<circle class="f{slot} ring" stroke-width="2" cx="{sx(ex):.1f}" cy="{sy(ey):.1f}" r="4"/>')
        o.append(f'<text class="ink2" x="{sx(ex) + 8:.1f}" y="{sy(ey) + 4:.1f}">{label}: {end_label(ey, yunit)}</text>')
    for i, note in enumerate(notes):
        o.append(f'<text class="muted" x="{L + pw + 8}" y="{T + ph - 110 + 14 * i}">{note}</text>')
    o.append("</svg>")
    out.write_text("\n".join(o) + "\n", encoding="utf-8")


def bar_chart(title, desc, groups, series_labels, ylabel, out):
    """groups: list of (label, [value or None per series]). >= 2 series get a legend."""
    W, H, L, R, T, B = 720, 340, 70, 30, 70, 60
    vals = [v for _, vs in groups for v in vs if v is not None]
    ymax = max(vals)
    ystep = nice_step(ymax)
    ymax = ystep * -(-ymax // ystep)
    pw, ph = W - L - R, H - T - B
    sy = lambda y: T + ph * (1 - y / ymax)
    n = len(series_labels)
    slot_w = pw / len(groups)
    bw = min(44, slot_w * 0.7 / n)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">',
         f"<title id='t'>{title}</title><desc id='d'>{desc}</desc><style>{STYLE}</style>",
         f'<rect class="surface" width="{W}" height="{H}" rx="8"/>',
         f'<text class="title ink" x="{L}" y="24">{title}</text>']
    if n >= 2:
        lx = L
        for k, label in enumerate(series_labels):
            o.append(f'<rect class="f{k + 1}" x="{lx}" y="38" width="12" height="12" rx="2"/>')
            o.append(f'<text class="ink2" x="{lx + 18}" y="48">{label}</text>')
            lx += 36 + 7 * len(label)
    y = 0.0
    while y <= ymax + 1e-9:
        o.append(f'<line class="grid" x1="{L}" y1="{sy(y):.1f}" x2="{L + pw}" y2="{sy(y):.1f}"/>')
        o.append(f'<text class="muted" x="{L - 8}" y="{sy(y) + 4:.1f}" text-anchor="end">{y:g}</text>')
        y += ystep
    for i, (label, vs) in enumerate(groups):
        cx = L + slot_w * (i + 0.5)
        x0 = cx - (n * bw + (n - 1) * 2) / 2          # 2px surface gap between adjacent bars
        for k, v in enumerate(vs):
            bx = x0 + k * (bw + 2)
            if v is None:
                o.append(f'<text class="muted" x="{bx + bw / 2:.1f}" y="{T + ph - 6}" text-anchor="middle">not run</text>')
                continue
            top, base = sy(v), T + ph
            r = min(4, (base - top) / 2)
            o.append(f'<path class="f{k + 1}" d="M{bx:.1f},{base} V{top + r:.1f} Q{bx:.1f},{top:.1f} {bx + r:.1f},{top:.1f} '
                     f'H{bx + bw - r:.1f} Q{bx + bw:.1f},{top:.1f} {bx + bw:.1f},{top + r:.1f} V{base} Z"/>')
            o.append(f'<text class="ink2" x="{bx + bw / 2:.1f}" y="{top - 6:.1f}" text-anchor="middle">{v:g} s</text>')
        o.append(f'<text class="muted" x="{cx:.1f}" y="{T + ph + 18}" text-anchor="middle">{label}</text>')
    o.append(f'<line class="axis" x1="{L}" y1="{T + ph}" x2="{L + pw}" y2="{T + ph}"/>')
    o.append(f'<text class="muted" x="16" y="{T + ph / 2}" text-anchor="middle" transform="rotate(-90 16 {T + ph / 2})">{ylabel}</text>')
    o.append("</svg>")
    out.write_text("\n".join(o) + "\n", encoding="utf-8")


def per_depth(samples):
    """Last distinct-state count seen at each BFS depth (machine-independent x axis)."""
    last = {}
    for _, depth, distinct, _ in samples:
        last[depth] = distinct
    return sorted(last.items())


def main() -> None:
    FIGURES.mkdir(exist_ok=True)

    # Figure 1: BFS growth by depth, upstream vs small config (E1, E1b).
    e1 = per_depth(parse_log(RESULTS / "E1-model-check.log")["samples"])
    e1b = per_depth(parse_log(RESULTS / "E1b-model-check-small.log")["samples"])
    line_chart(
        "BFS model checking of MCetcdraft: distinct states by search depth",
        "Distinct states TLC had found when it reached each BFS depth, for the upstream "
        "configuration and a smaller one. Both runs were stopped after 20 minutes at depth 16.",
        [("upstream config", [(float(d), s) for d, s in e1], 1, False),
         ("small config", [(float(d), s) for d, s in e1b], 2, False)],
        "BFS depth reached", "distinct states", "M", FIGURES / "e1-states-by-depth.svg",
        notes=("both stopped at 20 min;", "the small config is", "no smaller"))

    # Figure 2: full-trace validation, matching only vs upstream checks (E2d, E2f; same session).
    d = parse_log(RESULTS / "E2d-full-trace-matching-only.log")["samples"]
    f = parse_log(RESULTS / "E2f-full-trace-upstream-checks.log")["samples"]
    line_chart(
        "Validating the full example trace: states matched over time",
        "Distinct states (about one per trace line) validated per minute, with matching only "
        "and with the upstream invariants and etcdSpec property; same session, each run alone.",
        [("matching only", [(0.0, 0)] + [(t, s) for t, _, s, _ in d], 1, False),
         ("upstream checks", [(0.0, 0)] + [(t, s) for t, _, s, _ in f], 2, False)],
        "minutes since start", "distinct states (≈ trace lines)", "k",
        FIGURES / "e2-full-trace-progress.svg",
        notes=("upstream checks stopped", "at the 60-min limit;", "servers 6-10 join from",
               "trace line 3,108"),
        band=(3108 + 110, 4652 + 110, "servers 6-10 join"))

    # Figure 3: E7 ablation on the 1,000-line prefix, two repeats in one session.
    names = [("upstream", "full"), ("no etcdSpec", "no-etcdSpec"),
             ("no invariants", "no-invariants"), ("matching only", "no-both")]
    groups = []
    for label, key in names:
        row = []
        for prefix in ("E7c-ablation", "E7d-repeat"):
            p = RESULTS / f"{prefix}-{key}-prefix1000.log"
            row.append(parse_log(p)["seconds"] if p.exists() else None)
        groups.append((label, row))
    bar_chart(
        "Validating the first 1,000 lines: seconds per configuration",
        "Wall-clock seconds to validate the 1,000-line prefix with the upstream checks, without "
        "etcdSpec, without the invariants, and with matching only, in two repeats in one session.",
        groups, ["run 1", "run 2 (reverse order)"], "seconds (TLC-reported)", FIGURES / "e7-ablation.svg")


if __name__ == "__main__":
    main()
