"""All pre-publish gates in one bounded run (2026-12-03, after the overnight hang).

Why: on 2026-12-03 01:16 a gate chain in a background shell hung for 5.5 h. The page never became ready (a JS error), the first
shot timed out, and the second shot's Playwright call never returned, so nothing ever finished or reported.
Here every step runs as its own process with a hard timeout. When the timeout passes, the whole process tree (python, node,
msedge) is killed with taskkill /T /F. The run as a whole stops at TOTAL seconds. Each step's result is appended to the
report as it finishes, so a stop still leaves a record. A readiness probe runs first: if the page is not ready in 60 s, nothing
else runs and the reason (console error) is written.

usage: python -X utf8 gates.py <tag> [urlA for abbench]   -> out/<tag>/gates.txt; exit 0 only if every gate passed"""
import sys, os, signal, subprocess, time, re, json
D = os.path.dirname(os.path.abspath(__file__)); os.chdir(D)
CH = os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome")
TAG = sys.argv[1]; A = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8772/_live.html"
U = "http://localhost:8772/round2-threejs.html"; O = f"out/{TAG}"; os.makedirs(O, exist_ok=True)
TOTAL = 15 * 60; T0 = time.time(); REP = open(f"{O}/gates.txt", "w", encoding="utf-8"); verdict = {}
def w(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); REP.write(s + "\n"); REP.flush()
def run(name, cmd, limit):
    left = TOTAL - (time.time() - T0)
    if left < 20: w(f"[{name}] SKIPPED: total limit {TOTAL}s reached"); verdict[name] = "timeout"; return None
    lim = min(limit, left); t = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", start_new_session=(os.name != "nt"))
    try: out, _ = p.communicate(timeout=lim)
    except subprocess.TimeoutExpired:
        if os.name == "nt": subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        out = (p.communicate()[0] or "")
        w(f"[{name}] TIMEOUT after {lim:.0f}s (process tree killed); last output:", out[-600:]); verdict[name] = "timeout"; return None
    w(f"[{name}] exit {p.returncode} in {time.time() - t:.0f}s"); return out
PY = [sys.executable, "-X", "utf8"]
probe = r"""
import os, sys
from playwright.sync_api import sync_playwright
ch = os.environ.get("LUMEN_BROWSER", "msedge" if os.name == "nt" else "chrome")
with sync_playwright() as p:
    b = p.chromium.launch(channel=ch); pg = b.new_page(); m = []
    pg.on('console', lambda x: x.type == 'error' and m.append(x.text[:300])); pg.on('pageerror', lambda e: m.append(str(e)[:300]))
    pg.goto(sys.argv[1], timeout=30000)
    try: pg.wait_for_function("window.__r2 && (__r2.ready || __r2.error)", timeout=60000); st = pg.evaluate("JSON.stringify({ready: __r2.ready, error: __r2.error})")
    except Exception as e: st = 'NOT READY in 60 s'
    print('state', st); print('console', m); b.close()
"""
_m = open(os.path.join(D, "..", "..", "calibration", "round2-threejs.html"), "rb").read(); _lf = _m.count(b"\n") - _m.count(b"\r\n")  # #28: the CRLF rule (a sed -i once turned it all to LF)
w(f"[crlf] lines {_m.count(b'\n')} bare LF {_lf}"); verdict["crlf"] = "pass" if _lf == 0 else "fail"
import subprocess as _sp; _o = _sp.run(PY + ["swallow.py"], capture_output=True, text=True, encoding="utf-8").stdout; w("[swallow]", _o.strip()[-400:]); verdict["swallow"] = "pass" if "verdict PASS" in _o else "fail"  # #83 a // comment hiding code
out = run("probe", PY + ["-c", probe, U], 120) or ""
w(out.strip()[-800:])
if '"ready":true' not in out:
    w("STOP: page not ready, no other gate run"); verdict["probe"] = "fail"
else:
    verdict["probe"] = "pass"
    shots = [f"{O}/grid.png", "{mode:'grid',tone:'olive',t:0,seed:0}", f"{O}/blinds.png", "{mode:'blinds',tone:'olive',t:0,seed:0}",
             f"{O}/leaves.png", "{mode:'leaves',tone:'olive',t:0,seed:0}", f"{O}/teal.png", "{mode:'grid',tone:'teal',t:0,seed:0}"]
    o = run("shots", PY + ["shotmany.py", U] + shots, 240) or ""; w(o.strip()[-200:])
    o = run("parity-shot", PY + ["shotmany.py", U + "?parity=1", f"{O}/par.png", "{}"], 180) or ""; w(o.strip()[-200:])
    if os.path.exists(f"{O}/par.png"):
        import numpy as np; from PIL import Image
        a = np.asarray(Image.open("ref/par-after.png").convert("RGB")); b = np.asarray(Image.open(f"{O}/par.png").convert("RGB"))
        n = int((a != b).any(axis=2).sum()); w("parity diff px:", n); verdict["parity"] = "pass" if n == 0 else "fail"
    if all(os.path.exists(f"{O}/{k}.png") for k in ("grid", "blinds", "leaves", "teal")):
        o = run("measure", PY + ["../measure.py"] + [os.path.abspath(f"{O}/{k}.png") for k in ("grid", "blinds", "leaves", "teal")], 120) or ""
        sc = re.findall(r"(\d+)/10", o); w("measure", "/".join(sc), [l for l in o.splitlines() if "/10" in l])
        verdict["measure"] = "pass" if sc == ["9", "9", "9", "8"] else "check"
    o = run("errs", PY + ["errs.py", U], 120) or ""; w(o.strip()[-300:]); verdict["errs"] = "pass" if '"ready":true,"error":null' in o.replace(" ", "") and len(o.strip().splitlines()) == 1 else "fail"  # errs.py prints only error lines + the state line
    o = run("interact", PY + ["interact.py", f"{O}/interact"], 300) or ""; w("\n".join(l for l in o.splitlines() if '"pass": true' not in l)[-800:])
    verdict["interact"] = "pass" if "ALL PASS" in o else "fail"
    o = run("grab", PY + ["grab.py", f"{O}/grab", U], 240) or ""; w(chr(10).join(l for l in o.splitlines() if '"pass": true' not in l)[-800:])  # #79 pick up / set down / throw
    verdict["grab"] = "pass" if "ALL PASS" in o else "fail"
    o = run("abbench", PY + ["abbench.py", f"{O}/ab.txt", A, U, os.environ.get("AB_ROUNDS", "5")], 420 + 60 * max(0, int(os.environ.get("AB_ROUNDS", "5")) - 5)) or ""; w(o.strip()[-400:])
    m = re.search(r"B-A spawn ([+-][\d.]+)/([+-][\d.]+)/([+-][\d.]+)", o); mb = re.search(r"B median spawn ([\d.]+)/([\d.]+)/([\d.]+)", o)
    if m and mb:
        d = max(map(float, m.groups())); bm = max(map(float, mb.groups()))
        verdict["perf"] = "pass" if d <= .3 or bm <= 8 else f"fail (B-A max {d:+.2f}, B max median {bm:.2f})"
    o = run("mobbench", PY + ["mobbench.py", f"{O}/mob.txt", U, "3"], 240) or ""; w(o.strip()[-400:]); verdict["mobile"] = "pass" if "errors: []" in o else "fail"
    o = run("walkbtn", PY + ["walkbtn.py", f"{O}/walkbtn", U], 240) or ""; w(o.strip()[-500:]); verdict["walkbtn"] = "pass" if "ALL PASS" in o else "fail"
    o = run("budget", PY + ["budget.py"], 60) or ""; w(o.strip()[-500:]); verdict["budget"] = "pass" if "verdict PASS" in o else "fail"
    o = run("pubfiles", PY + ["pubfiles.py", f"{O}/files.json", U], 240) or ""; w(o.strip()[-500:]); verdict["pubfiles"] = "pass" if "verdict PASS" in o else "fail"
w(f"total {time.time() - T0:.0f}s"); w("VERDICT", json.dumps(verdict, ensure_ascii=False))
KEYS = {"probe", "parity", "measure", "errs", "interact", "grab", "perf", "mobile", "walkbtn", "budget", "pubfiles", "crlf", "swallow"}  # 13 gates (9 + #10 walkbtn + #28 crlf + #79 grab + #83 swallow)
ok = set(verdict) == KEYS and all(v == "pass" for v in verdict.values())
w("ALL GATES", "PASS" if ok else "NOT PASSED"); sys.exit(0 if ok else 1)
