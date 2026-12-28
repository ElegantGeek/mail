"""Every 3 s: what the largest rustc and all of them take (memory + swap), and how the machine is."""
import glob, os, sys, time
out = open(sys.argv[1], 'w', buffering=1)
print('s,crate,one_mb,one_rss_mb,all_mb,available_mb,swap_used_mb,zram_data_mb,zram_mem_mb,psi_full10', file=out)
t0 = time.time()
def kb(text, key):
    for l in text.splitlines():
        if l.startswith(key + ':'): return int(l.split()[1])
    return 0
while True:
    best, total = (0, 0, ''), 0
    for p in glob.glob('/proc/[0-9]*'):
        try:
            if open(p + '/comm').read().strip() not in ('rustc', 'ld', 'ld.lld', 'rust-lld', 'lld'): continue
            s = open(p + '/status').read(); a = open(p + '/cmdline').read().split('\0')
        except OSError: continue
        rss = kb(s, 'VmRSS'); m = rss + kb(s, 'VmSwap'); total += m
        if m > best[0]: best = (m, rss, a[a.index('--crate-name') + 1] if '--crate-name' in a else a[0][-20:])
    i = open('/proc/meminfo').read(); z = [0, 0]
    for f in glob.glob('/sys/block/zram*/mm_stat'):
        v = open(f).read().split(); z[0] += int(v[0]) >> 20; z[1] += int(v[2]) >> 20
    psi = open('/proc/pressure/memory').read().splitlines()[1].split()[1][6:]
    print(int(time.time() - t0), best[2], best[0] >> 10, best[1] >> 10, total >> 10, kb(i, 'MemAvailable') >> 10,
          (kb(i, 'SwapTotal') - kb(i, 'SwapFree')) >> 10, *z, psi, sep=',', file=out)
    time.sleep(3)
