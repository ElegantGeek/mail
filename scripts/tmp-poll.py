"""poll.py LOG TITLE : until it is ended, notes time and highest memory of each rustc and build script, and the least memory free."""
import os, re, signal, sys, time
seen = {}; free = [1e9]
def avail(): return int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) * 1024 / 1e9
def out(*_):
    with open(sys.argv[1], "a") as f:
        f.write(f"== {sys.argv[2]}: {time.time()-T:.0f} s, least memory free {free[0]:.2f} GB, at the start {F:.2f} GB\n")
        for (pid, _s), (name, kind, first, last, peak) in sorted(seen.items(), key=lambda x: x[1][2]):
            if last - first > 5 or name.startswith("flectar"):
                f.write(f"  {name:28} {kind:11} {last-first:6.0f} s  {peak/1e6:6.2f} GB (from {first-T:.0f} s)\n")
    sys.exit(0)
T = time.time(); F = avail(); signal.signal(signal.SIGTERM, out)
while True:
    free[0] = min(free[0], avail())
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            a = open(f"/proc/{pid}/cmdline").read().split("\0")
            exe = os.path.basename(a[0])
            if exe in ("rustc", "clippy-driver") and "--crate-name" in a:
                name = a[a.index("--crate-name") + 1]
                emit = next((x for x in a if x.startswith("--emit")), "")
                kind = ("build" if "link" in emit or "obj" in emit else "check") + ("+test" if "--test" in a else "")
            elif exe.startswith("build-script") and "flectar" in a[0]: name, kind = "flectar build script", "run"
            else: continue
            peak = int(re.search(r"VmHWM:\s+(\d+)", open(f"/proc/{pid}/status").read())[1]) * 1024 / 1000
            s = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[19]
        except (OSError, TypeError, ValueError, IndexError): continue
        k = (pid, s); now = time.time(); o = seen.get(k)
        seen[k] = (name, kind, o[2] if o else now, now, max(peak, o[4] if o else 0))
    time.sleep(0.3)
