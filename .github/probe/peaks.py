import csv, sys
rows = list(csv.DictReader(open(sys.argv[1]))); best = {}
for r in rows:
    c = r['crate']; m = int(r['one_mb'])
    b = best.setdefault(c, [0, 0, 0]); b[0] = max(b[0], m); b[1] += 1
    if b[0] == m: b[2] = int(r['s'])
print('crate, peak MB of one process (memory + swap), samples as the largest, at second')
for c, b in sorted(best.items(), key=lambda x: -x[1][0])[:12]: print(f'  {c:32} {b[0]:7} {b[1]:5} {b[2]:6}')
top = max(rows, key=lambda r: int(r['all_mb'])); print('all together:', top)
for k in ('swap_used_mb', 'zram_data_mb', 'zram_mem_mb'): print(k, max(int(r[k]) for r in rows))
print('least available MB', min(int(r['available_mb']) for r in rows), ' highest memory stall %', max(float(r['psi_full10']) for r in rows))
