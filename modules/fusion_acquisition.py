import pandas as pd
def _num(d, k):
    x = d.get(k)
    return None if x is None or pd.isna(x) else float(x)
def societe(N, info):
    return dict(N=int(info["Nombre d'actions"]), cp=_num(N, "cp"), tp=_num(N, "total_passif"),
                dettes=_num(N, "dettes_fin"), rn=_num(N, "rn"), rex=_num(N, "rex"),
                chf=_num(N, "ch_fin"), dot=_num(N, "dotations"), nom=str(info["Dénomination"]))
def valorisation(S, per_s, mult_s):
    ebe = S["rex"] + S["dot"] if S["rex"] is not None and S["dot"] is not None else None
    vals = {}
    if per_s and S["rn"] > 0:
        vals["Multiple de résultat (PER sectoriel)"] = per_s * S["rn"]
    if mult_s and ebe:
        vals["Multiple d'EBE (VE/EBE sectoriel, dettes déduites)"] = mult_s * ebe - S["dettes"]
    return vals, ebe
def calcul_fa(A, T, p):
    vals, ebe_t = valorisation(T, p["per_s"], p["mult_s"])
    if not vals:
        return None
    v_auto = sum(vals.values()) / len(vals)
    v100 = v_auto * (1 + p["prime"])
    prix = v100 * p["pct"]
    frais = p["frais"] * prix
    dette_new = p["cash"] * prix + frais
    eq_new = (1 - p["cash"]) * prix
    n_new = eq_new / A["P"]
    N_pf = A["N"] + n_new
    interets = dette_new * p["taux"]
    rn_pf = A["rn"] + p["pct"] * T["rn"] + (p["syn"] - interets) * (1 - p["imp"])
    bpa_av, bpa_pf = A["rn"] / A["N"], rn_pf / N_pf
    s_star = (bpa_av * N_pf - A["rn"] - p["pct"] * T["rn"]) / (1 - p["imp"]) + interets
    goodwill = prix - p["pct"] * T["cp"]
    total = A["tp"] + T["tp"] + goodwill
    cp_tot = A["cp"] + eq_new - frais + (1 - p["pct"]) * T["cp"]
    dettes_pf = A["dettes"] + T["dettes"] + dette_new
    couv = None
    if None not in (A["rex"], T["rex"], A["chf"], T["chf"]) and (A["chf"] + T["chf"] + interets) > 0:
        couv = (A["rex"] + T["rex"] + p["syn"]) / (A["chf"] + T["chf"] + interets)
    return dict(vals=vals, v_auto=v_auto, v100=v100, prix=prix, prix_action=v100 / T["N"], frais=frais,
                dette_new=dette_new, eq_new=eq_new, n_new=n_new, N_pf=N_pf,
                parite=((1 - p["cash"]) * v100 / T["N"]) / A["P"], interets=interets, rn_pf=rn_pf,
                bpa_av=bpa_av, bpa_pf=bpa_pf, relution=bpa_pf / bpa_av - 1, s_star=s_star, goodwill=goodwill,
                total=total, cp_tot=cp_tot, dettes_pf=dettes_pf, aut_pf=cp_tot / total, end_pf=dettes_pf / cp_tot,
                couv=couv, per_paye=v100 / T["rn"] if T["rn"] > 0 else None,
                ve_ebe_paye=(v100 + T["dettes"]) / ebe_t if ebe_t else None,
                det_acq=A["N"] / N_pf, det_vend=n_new / N_pf)
