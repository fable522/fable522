import sys, re
rows = {}; fam = None; ubs = {}
for line in open(sys.argv[1]):
    m = re.match(r'(F\d\d): UB mean ([\d.]+)', line)
    if m: fam = m.group(1); ubs[fam] = float(m.group(2)); continue
    m = re.match(r'\s+(\S+)\s+ratio\s+(-?[\d.]+)\s+score\s+(-?[\d.]+)\s+±\s*([\d.]+)\s+invalid\s+([\d.]+)', line)
    if m and fam: rows.setdefault(m.group(1), {})[fam] = (float(m.group(2)), float(m.group(5)))
fams = sorted(ubs)
print('policy'.ljust(13) + ''.join(f.rjust(7) for f in fams))
for p in sorted(rows, key=lambda p: -sum(rows[p].get(f,(0,0))[0] for f in fams)):
    print(p.ljust(13) + ''.join(f"{rows[p].get(f,(float('nan'),0))[0]:7.3f}" for f in fams))
print('invalid accepted per run')
for p in ['LIX','GREEDY','STRONG','V1_RULES','FIFO','MARKET']:
    print(p.ljust(13) + ''.join(f"{rows[p].get(f,(0,float('nan')))[1]:7.2f}" for f in fams))
