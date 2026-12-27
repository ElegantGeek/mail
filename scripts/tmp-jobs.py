"""jobs.py LOG : how many compilers fit side by side, from the highest memory of each but the interface's"""
import re, sys
p = sorted((float(m[2]) for m in re.finditer(r"^  (\w+) +build\S* +\d+ s +([\d.]+) GB", open(sys.argv[1]).read(), re.M) if m[1] != "flectar_mail_ui"), reverse=True)
print("highest:", p[:6], file=sys.stderr)
for n in (4, 2):
    if len(p) >= n and sum(p[:n]) <= 13.5: print(n); break
