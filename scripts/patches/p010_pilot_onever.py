p='scripts/pilot_items.py'
s=open(p).read()
s=s.replace("    for _ in range(8):\n        ps = R.sample","    for _ in range(16):\n        ps = R.sample")
s=s.replace("    for _ in range(6):\n        p = R.choice","    for _ in range(14):\n        p = R.choice")
a='''def main():
    items = phi_items() + powmod_items() + premise_items()'''
b='''def one_per_claim(pairs):
    """Keep exactly one version (correct or flawed) of each generated claim so items cannot be cross-checked."""
    out, i = [], 0
    while i < len(pairs):
        if i + 1 < len(pairs) and pairs[i]["kind"] == "correct" and pairs[i + 1]["kind"] == "flaw":
            out.append(pairs[i] if R.random() < 0.5 else pairs[i + 1])
            i += 2
        else:
            out.append(pairs[i])
            i += 1
    return out


def main():
    items = one_per_claim(phi_items()) + one_per_claim(powmod_items()) + premise_items()'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
