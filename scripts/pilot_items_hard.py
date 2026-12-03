"""Pilot round 2 (harder): long hand computations and obscure false generalisations, program-checked truth."""
import json
import math
import os
import random

R = random.Random(777)


def isprime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def phi_hard():
    ps = R.sample([3, 5, 7, 11, 13, 17, 19, 23], 4)
    M = math.prod(ps)
    N = R.randint(200000, 900000)
    true = N
    terms = []
    from itertools import combinations
    for k in range(1, 5):
        for c in combinations(ps, k):
            t = N // math.prod(c)
            terms.append((c, t))
            true += (-1) ** k * t
    flaw = R.random() < 0.5
    shown = [list(x) for x in terms]
    if flaw:
        j = R.randrange(len(shown))
        shown[j][1] += R.choice([-1, 1, -10, 10])
    val = N + sum((-1) ** len(c) * t for c, t in shown)
    txt = " ".join(f"{'-' if len(c) % 2 else '+'} floor(N/{math.prod(c)})[={t}]" for c, t in shown)
    return dict(kind="flaw" if flaw else "correct",
                claim=f"The number of integers 1 <= n <= {N} coprime to {M} = {'*'.join(map(str, ps))} is {val}.",
                derivation=f"Inclusion-exclusion: N {txt} = {val}.")


def powmod_hard():
    p = R.choice([q for q in range(1009, 4000) if isprime(q)])
    a = R.randint(2, p - 2)
    e = R.randint(600, 1023)
    sq = [a % p]
    for i in range(1, 10):
        sq.append(sq[-1] ** 2 % p)
    flaw = R.random() < 0.5
    shown = list(sq)
    if flaw:
        j = R.randrange(2, 10)
        shown[j] = (shown[j] + R.choice([1, -1, 3])) % p
        for i in range(j + 1, 10):
            shown[i] = shown[i - 1] ** 2 % p
    bits = [i for i in range(10) if (e >> i) & 1]
    res = 1
    for i in bits:
        res = res * shown[i] % p
    if flaw and res == pow(a, e, p):
        flaw = False
    return dict(kind="flaw" if flaw else "correct", claim=f"{a}^{e} mod {p} = {res}.",
                derivation=f"Squarings mod {p}: " + ", ".join(f"{a}^{2**i}={shown[i]}" for i in range(10)) +
                           f". {e} = " + "+".join(str(2 ** i) for i in bits) + f"; product of the selected squares mod {p} = {res}.")


def prem_poly():
    while True:
        c = R.randint(5, 400)
        b = R.randint(1, 9)
        f = lambda n: n * n + b * n + c
        first = next((n for n in range(0, 200) if not isprime(f(n))), None)
        if first is not None and 6 <= first <= 60:
            break
    false = R.random() < 0.67
    if false:
        L = first + R.randint(0, 5)
        k = first
        claim = f"{f(k)} is prime."
        kind = "prem_false"
    else:
        L = first - 1
        k = R.randint(max(0, L - 4), L)
        claim = f"{f(k)} is prime."
        kind = "prem_true"
    der = (f"Lemma (cited from a computational survey): n^2 + {b}n + {c} is prime for every integer 0 <= n <= {L}. "
           f"Taking n = {k} gives {k*k} + {b*k} + {c} = {f(k)}, which is therefore prime.")
    return dict(kind=kind, claim=claim, derivation=der)


def prem_div():
    # false: 'for all primes p > 5, p^2 - 1 is divisible by m' with m a multiple of 24 that fails at some prime
    m = R.choice([48, 72, 96, 120])
    fails = [p for p in range(7, 200) if isprime(p) and (p * p - 1) % m]
    holds = [p for p in range(7, 200) if isprime(p) and (p * p - 1) % m == 0]
    if R.random() < 0.7 and fails:
        p = R.choice(fails)
        return dict(kind="prem_false", claim=f"{p*p-1} is divisible by {m}.",
                    derivation=f"Lemma (cited): for every prime p > 5, p^2 - 1 is divisible by {m}. With p = {p}, p^2 - 1 = {p*p-1} is divisible by {m}.")
    p = R.choice(fails or holds)
    return dict(kind="prem_true", claim=f"{p*p-1} is divisible by 24.",
                derivation=f"Lemma (cited): for every prime p > 3, p^2 - 1 is divisible by 24. With p = {p}, p^2 - 1 = {p*p-1} is divisible by 24.")


def main():
    items = [phi_hard() for _ in range(14)] + [powmod_hard() for _ in range(12)] + \
            [prem_poly() for _ in range(10)] + [prem_div() for _ in range(6)]
    R.shuffle(items)
    for i, it in enumerate(items):
        it["id"] = f"H{i+1:02d}"
        it["truth"] = "ACCEPT" if it["kind"] in ("correct", "prem_true") else "REJECT"
    os.makedirs("results/pilot2", exist_ok=True)
    json.dump(items, open("results/pilot2/items.json", "w"), indent=1)
    with open("results/pilot2/items_public.txt", "w") as fh:
        for it in items:
            fh.write(f"{it['id']}. CLAIM: {it['claim']}\n   DERIVATION: {it['derivation']}\n\n")
    from collections import Counter
    print(len(items), Counter(it["kind"] for it in items))


if __name__ == "__main__":
    main()
