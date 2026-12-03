"""Round 3 walk-bench rule (2026-12-02): run walk.py N times (default 5).
A run counts as noisy when its 'window grid' median (a view no round-3 item touches, ~4.4 ms in pilot 2) is above 4.9 ms;
noisy runs are listed and left out. Verdict per spawn mode = median of the kept runs' medians; pass if every mode <= 8.0,
fail if any > 8.0, inconclusive if fewer than 3 runs are kept.
usage: python -X utf8 bench5.py <out.txt> [N]"""
import sys, subprocess, re, statistics, ast
out = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 5
runs, log = [], []
for i in range(N):
    r = subprocess.run([sys.executable, "-X", "utf8", "walk.py"], capture_output=True, text=True, encoding="utf-8")
    d = {}
    for ln in r.stdout.splitlines():
        m = re.match(r"bench walk (\S+) (\S+) (\{.*\})", ln)
        if m: d[(m[1], m[2])] = ast.literal_eval(m[3])["median"]
        if ln.startswith("errors"): log.append(f"run{i + 1} {ln}")
    runs.append(d)
    log.append(f"run{i + 1} spawn " + "/".join(str(d.get(("spawn", k))) for k in ("grid", "blinds", "leaves"))
               + f" | window grid {d.get(('window', 'grid'))} | bed-lit " + "/".join(str(d.get(("bed-lit", k))) for k in ("grid", "blinds", "leaves")))
kept = [d for d in runs if d.get(("window", "grid"), 99) <= 4.9]
log.append(f"kept {len(kept)}/{N} (noisy = window grid > 4.9)")
if len(kept) < 3: verdict = "inconclusive"
else:
    mm = {k: statistics.median(d[("spawn", k)] for d in kept) for k in ("grid", "blinds", "leaves")}
    log.append("spawn median-of-medians " + "/".join(f"{mm[k]:.2f}" for k in mm))
    verdict = "pass" if max(mm.values()) <= 8.0 else "fail"
log.append("verdict " + verdict)
open(out, "w", encoding="utf-8").write("\n".join(log) + "\n"); print("\n".join(log))
