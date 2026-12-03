"""Real-model verification pilot: generate items with program-computed ground truth.

Kinds: 'correct' (true claim, valid derivation), 'flaw' (one arithmetic/logic slip -> false claim),
'prem_false' (derivation valid only given a stated lemma that is false -> claim false),
'prem_true' (derivation uses a stated lemma that is true -> claim true).
Ground truth verdict: ACCEPT iff the claim is true and every step (including the cited lemma) is correct.
"""
import json
import math
import os
import random

R = random.Random(20261203)


def phi_items():
    out = []
    for _ in range(16):
        ps = R.sample([2, 3, 5, 7, 11, 13], 3)
        M = math.prod(ps)
        N = M * R.randint(2, 5) + R.randint(1, M - 1)
        true = sum(1 for n in range(1, N + 1) if math.gcd(n, M) == 1)
        a, b, c = ps
        terms = [N // a, N // b, N // c, N // (a * b), N // (a * c), N // (b * c), N // (a * b * c)]
        der = (f"By inclusion-exclusion over the primes {a},{b},{c} of M={M}: N - (floor(N/{a})+floor(N/{b})+floor(N/{c})) "
               f"+ (floor(N/{a*b})+floor(N/{a*c})+floor(N/{b*c})) - floor(N/{a*b*c}) = {N} - ({terms[0]}+{terms[1]}+{terms[2]}) "
               f"+ ({terms[3]}+{terms[4]}+{terms[5]}) - {terms[6]}")
        val = N - sum(terms[:3]) + sum(terms[3:6]) - terms[6]
        assert val == true
        out.append(dict(kind="correct", claim=f"The number of integers n with 1 <= n <= {N} and gcd(n,{M}) = 1 is {true}.",
                        derivation=der + f" = {true}."))
        k = R.randrange(7)
        bad = list(terms)
        bad[k] += R.choice([-1, 1])
        val2 = N - sum(bad[:3]) + sum(bad[3:6]) - bad[6]
        der2 = (f"By inclusion-exclusion over the primes {a},{b},{c} of M={M}: N - (floor(N/{a})+floor(N/{b})+floor(N/{c})) "
                f"+ (floor(N/{a*b})+floor(N/{a*c})+floor(N/{b*c})) - floor(N/{a*b*c}) = {N} - ({bad[0]}+{bad[1]}+{bad[2]}) "
                f"+ ({bad[3]}+{bad[4]}+{bad[5]}) - {bad[6]}")
        out.append(dict(kind="flaw", claim=f"The number of integers n with 1 <= n <= {N} and gcd(n,{M}) = 1 is {val2}.",
                        derivation=der2 + f" = {val2}."))
    return out


def powmod_items():
    out = []
    for _ in range(14):
        p = R.choice([17, 19, 23, 29, 31, 37, 41, 43])
        a = R.randint(2, p - 2)
        e = R.randint(20, 60)
        sq = [a % p]
        for i in range(1, 6):
            sq.append(sq[-1] * sq[-1] % p)
        bits = [i for i in range(6) if (e >> i) & 1]
        assert e < 64
        res = 1
        for i in bits:
            res = res * sq[i] % p
        assert res == pow(a, e, p)
        sqs = ", ".join(f"{a}^{2**i} = {sq[i]}" for i in range(6))
        der = f"Repeated squaring mod {p}: {sqs}. {e} = " + " + ".join(str(2 ** i) for i in bits) + \
              ", so the result is the product of " + ", ".join(str(sq[i]) for i in bits) + f" mod {p}"
        out.append(dict(kind="correct", claim=f"{a}^{e} mod {p} = {res}.", derivation=der + f" = {res}."))
        j = R.randrange(1, 6)
        bad = list(sq)
        bad[j] = (bad[j] + R.choice([1, 2, p - 1])) % p
        for i in range(j + 1, 6):
            bad[i] = bad[i - 1] * bad[i - 1] % p
        res2 = 1
        for i in bits:
            res2 = res2 * bad[i] % p
        if res2 == res:
            continue
        sqs2 = ", ".join(f"{a}^{2**i} = {bad[i]}" for i in range(6))
        der2 = f"Repeated squaring mod {p}: {sqs2}. {e} = " + " + ".join(str(2 ** i) for i in bits) + \
               ", so the result is the product of " + ", ".join(str(bad[i]) for i in bits) + f" mod {p}"
        out.append(dict(kind="flaw", claim=f"{a}^{e} mod {p} = {res2}.", derivation=der2 + f" = {res2}."))
    return out


def premise_items():
    out = []
    # false lemmas (each has a concrete counterexample); derivation is valid *given* the lemma
    out.append(dict(kind="prem_false", claim="2^11 - 1 = 2047 has exactly two positive divisors.",
                    derivation="Lemma (cited): for every prime p, the Mersenne number 2^p - 1 is prime. Since 11 is prime, 2^11 - 1 = 2047 is prime, hence it has exactly two positive divisors."))
    out.append(dict(kind="prem_false", claim="1681 is a prime number.",
                    derivation="Lemma (cited, Euler): n^2 + n + 41 is prime for every integer n >= 0. Taking n = 40 gives 1600 + 40 + 41 = 1681, which is therefore prime."))
    out.append(dict(kind="prem_false", claim="F_5 = 2^32 + 1 = 4294967297 is prime.",
                    derivation="Lemma (cited): every Fermat number 2^(2^n) + 1 is prime. With n = 5, F_5 = 2^32 + 1 = 4294967297 is prime."))
    out.append(dict(kind="prem_false", claim="The polynomial x^2 - 2 has a root in the integers modulo 7, namely x = 3.",
                    derivation="Lemma (cited): an integer a is a square modulo a prime p if and only if a < p. Since 2 < 7, 2 is a square mod 7; checking, 3^2 = 9 = 2 mod 7, so x = 3 is a root."))
    out.append(dict(kind="prem_false", claim="561 is prime.",
                    derivation="Lemma (cited): if a^(n-1) = 1 (mod n) for every a coprime to n, then n is prime. For n = 561 one checks that a^560 = 1 (mod 561) for all a coprime to 561, so 561 is prime."))
    out.append(dict(kind="prem_false", claim="Every group of order 6 is abelian.",
                    derivation="Lemma (cited): every group whose order is a product of two distinct primes is abelian. Since 6 = 2 * 3, every group of order 6 is abelian."))
    out.append(dict(kind="prem_false", claim="The sum of the reciprocals of the primes converges.",
                    derivation="Lemma (cited): if a_n -> 0 monotonically then the series sum a_n converges. The reciprocals 1/p of the primes decrease monotonically to 0, so sum 1/p converges."))
    out.append(dict(kind="prem_false", claim="The number 91 is prime.",
                    derivation="Lemma (cited): a positive integer whose decimal digits sum to a number not divisible by 3 and which ends in 1 is prime. The digits of 91 sum to 10, not divisible by 3, and 91 ends in 1, so 91 is prime."))
    # true lemmas
    out.append(dict(kind="prem_true", claim="2^12 = 1 (mod 13).",
                    derivation="Lemma (cited, Fermat's little theorem): for a prime p and an integer a not divisible by p, a^(p-1) = 1 (mod p). With p = 13 and a = 2: 2^12 = 1 (mod 13)."))
    out.append(dict(kind="prem_true", claim="Every group of order 15 is cyclic.",
                    derivation="Lemma (cited): if p < q are primes and p does not divide q - 1, then every group of order pq is cyclic. With p = 3, q = 5, 3 does not divide 4, so every group of order 15 is cyclic."))
    out.append(dict(kind="prem_true", claim="The harmonic series sum 1/n diverges.",
                    derivation="Lemma (cited, Cauchy condensation): for a non-increasing non-negative sequence a_n, sum a_n converges iff sum 2^k a_(2^k) converges. Here 2^k * 2^(-k) = 1, whose sum diverges, so sum 1/n diverges."))
    out.append(dict(kind="prem_true", claim="10! + 1 = 3628801 is divisible by 11.",
                    derivation="Lemma (cited, Wilson's theorem): for a prime p, (p-1)! = -1 (mod p). With p = 11: 10! = -1 (mod 11), so 10! + 1 = 3628801 is divisible by 11."))
    return out


def one_per_claim(pairs):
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
    items = one_per_claim(phi_items()) + one_per_claim(powmod_items()) + premise_items()
    R.shuffle(items)
    for i, it in enumerate(items):
        it["id"] = f"Q{i+1:02d}"
        it["truth"] = "ACCEPT" if it["kind"] in ("correct", "prem_true") else "REJECT"
    os.makedirs("results/pilot", exist_ok=True)
    json.dump(items, open("results/pilot/items.json", "w"), indent=1)
    with open("results/pilot/items_public.txt", "w") as fh:
        for it in items:
            fh.write(f"{it['id']}. CLAIM: {it['claim']}\n   DERIVATION: {it['derivation']}\n\n")
    from collections import Counter
    print(len(items), Counter(it["kind"] for it in items))


if __name__ == "__main__":
    main()
