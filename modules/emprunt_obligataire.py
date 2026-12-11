import pandas as pd
def echeancier(N, c, n, f, mode, prime):
    T = int(n * f); r = c / f; cap = N
    annuite = N * r / (1 - (1 + r) ** -T) if r > 0 else N / T
    lignes = []
    for k in range(1, T + 1):
        interet = cap * r
        if mode == "In fine": amort = N if k == T else 0.0
        elif mode == "Amortissement constant": amort = N / T
        else: amort = annuite - interet
        p = amort * prime; flux = interet + amort + p
        lignes.append({"Période": k, "Année": k / f, "Capital début": cap, "Intérêt": interet, "Amortissement": amort, "Prime de remb.": p, "Flux total": flux, "Capital fin": max(cap - amort, 0.0)})
        cap -= amort
    return pd.DataFrame(lignes)
def valeur(df, y, f):
    return sum(fl / (1 + y / f) ** k for k, fl in zip(df["Période"], df["Flux total"]))
def taux_actuariel(investi, df, f):
    lo, hi = -0.5, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        van = investi - sum(fl / (1 + mid) ** k for k, fl in zip(df["Période"], df["Flux total"]))
        lo, hi = (lo, mid) if van > 0 else (mid, hi)
    return (1 + mid) ** f - 1
