import pandas as pd
from modules.emprunt_obligataire import echeancier, valeur, taux_actuariel
from modules.ipo import calcul_ipo
from modules.fusion_acquisition import societe, valorisation, calcul_fa
from modules import diagnostic
from documents.avis import calculer

VN = 100_000.0
RANG = {"Favorable": 2, "Favorable sous conditions": 1, "Réservé": 0}
PAR_DEFAUT = {"per_s": 12.0, "mult_s": 7.0, "impot": 0.30}
FRAIS = {"emprunt": 0.003, "ipo": 0.03, "fa": 0.02}
NOMS = {"emprunt": "Emprunt obligataire", "augmentation": "Augmentation de capital",
        "ipo": "Introduction en bourse", "fa": "Fusion-acquisition (acquéreur)"}


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def _g(info, cle):
    v = info.get(cle)
    return None if v is None or pd.isna(v) else float(v)


def hypotheses(info):
    """Données de marché : lues dans le fichier si présentes, sinon hypothèses par défaut."""
    H, src = {}, {}
    for k, cle, ech in (("per_s", "PER sectoriel", 1.0), ("mult_s", "VE/EBE sectoriel", 1.0),
                        ("impot", "Taux d'impôt (%)", 0.01), ("taux_marche", "Taux de marché (%)", 0.01)):
        v = _g(info, cle)
        if v is not None:
            H[k], src[k] = v * ech, "fichier"
        elif k in PAR_DEFAUT:
            H[k], src[k] = PAR_DEFAUT[k], "hypothèse par défaut"
        else:
            H[k], src[k] = None, "coût moyen de la dette"
    return H, src


def base(N, info):
    S = societe(N, info)
    S["vn"] = float(info["Valeur nominale (MAD)"])
    S["cours"] = _g(info, "Cours de référence (MAD)")
    cote = str(info.get("Société cotée (Oui/Non)", "")).strip().lower()
    S["cote"] = True if cote.startswith("o") else False if cote.startswith("n") else None
    return S


def _evaluer(op, d, params, obj):
    a = calculer(op, d)
    ne = len(a["forces"]) + len(a["vigilances"])
    return dict(op=op, params=params, d=d, avis=a, score=len(a["forces"]) / ne if ne else 0.0,
                obj=obj, rang=RANG[a["verdict"]])


def classer(scs):
    return sorted(scs, key=lambda s: (s["rang"], s["score"], s["obj"]), reverse=True)


# ---------------------------------------------------------------- emprunt obligataire
def sc_emprunt(S, H):
    cp, tp, dettes, rex, chf = S["cp"], S["tp"], S["dettes"], S["rex"], S["chf"]
    c = chf / dettes if chf and dettes > 0 else (H["taux_marche"] or 0.04)
    y = H["taux_marche"] or c
    frais, out = FRAIS["emprunt"], []
    for cible in (0.6, 0.8, 1.0, 1.2, 1.4):
        capacite = cible * cp - dettes
        if capacite < VN:
            continue
        N = int(capacite // VN) * VN
        for n in (5, 7, 10):
            for mode in ("In fine", "Amortissement constant", "Annuité constante"):
                df = echeancier(N, c, n, 1, mode, 0.0)
                tra, tre = taux_actuariel(N, df, 1), taux_actuariel(N * (1 - frais), df, 1)
                vp = valeur(df, y, 1)
                dur = sum(k * fl / (1 + y) ** k for k, fl in zip(df["Période"], df["Flux total"])) / vp
                dm = dur / (1 + y)
                conv = sum(fl * k * (k + 1) / (1 + y) ** (k + 2) for k, fl in zip(df["Période"], df["Flux total"])) / vp
                interets = df["Intérêt"].sum()
                chocs = [-0.01, -0.005, 0.0, 0.005, 0.01]
                scen = pd.DataFrame({
                    "Choc (pb)": [int(ch * 10000) for ch in chocs],
                    "Taux de marché (%)": [fmt((y + ch) * 100) for ch in chocs],
                    "Prix (% du nominal)": [fmt(valeur(df, max(y + ch, 0), 1) / N * 100) for ch in chocs],
                    "Variation vs base (%)": [fmt((valeur(df, max(y + ch, 0), 1) / vp - 1) * 100) for ch in chocs]})
                aff = df.copy()
                aff["Année"] = aff["Année"].map(lambda v: fmt(v))
                for col in ["Capital début", "Intérêt", "Amortissement", "Prime de remb.", "Flux total", "Capital fin"]:
                    aff[col] = aff[col].map(lambda v: fmt(v, 0))
                couv_ap = None if not (rex and chf) else rex / (chf + N * c)
                d = dict(S=S, cible=cible, flux=df, chocs_num=pd.DataFrame({"Choc (pb)": [int(ch * 10000) for ch in chocs],
                         "Prix (% du nominal)": [valeur(df, max(y + ch, 0), 1) / N * 100 for ch in chocs]}),
                         emetteur=S["nom"], N=N, vn=VN, c=c, n=n, f=1, mode=mode, pe=1.0, prime=0.0, frais=frais,
                         y=y, tra=tra, tre=tre, vp_pct=vp / N * 100, dur=dur, dm=dm, conv=conv, interets=interets,
                         scen=scen, echeancier=aff, aut_ap=cp / (tp + N), end_ap=(dettes + N) / cp, couv_ap=couv_ap)
                params = f"{fmt(N, 0)} MAD sur {n} ans, {mode.lower()}"
                out.append(_evaluer("emprunt", d, params, (N, -dm)))
    return out


# ---------------------------------------------------------------- augmentation de capital
def sc_augmentation(S, H):
    N, vn, cp, tp, rn = S["N"], S["vn"], S["cp"], S["tp"], S["rn"]
    P0 = S["cours"] or cp / N
    aut, out = cp / tp, []
    for t in (0.30, 0.35, 0.40, 0.45, 0.50):
        if aut >= t:
            continue
        besoin = (t * tp - cp) / (1 - t)
        for dec in (0.10, 0.15, 0.20):
            Pe = P0 * (1 - dec)
            if Pe < vn:
                continue
            b = max(1, round(N * Pe / besoin))
            n = N // b
            if n < 1:
                continue
            montant, prix_ex = n * Pe, (N * P0 + n * Pe) / (N + n)
            dps, dilution = P0 - prix_ex, n / (N + n)
            bpa_av, bpa_ap = rn / N, rn / (N + n)
            aut_ap = (cp + montant) / (tp + montant)
            tableau = pd.DataFrame({
                "Indicateur": ["Nombre d'actions", "Capitalisation (MAD)", "Capitaux propres (MAD)",
                               "Valeur comptable par action (MAD)", "BPA à résultat constant (MAD)", "Autonomie financière"],
                "Avant": [fmt(N, 0), fmt(N * P0, 0), fmt(cp, 0), fmt(cp / N), fmt(bpa_av), fmt(aut * 100) + " %"],
                "Après": [fmt(N + n, 0), fmt(prix_ex * (N + n), 0), fmt(cp + montant, 0), fmt((cp + montant) / (N + n)),
                          fmt(bpa_ap), fmt(aut_ap * 100) + " %"]})
            k = N * 0.01
            nouv = k * n / N
            compare = pd.DataFrame({
                "": ["Participation avant", "Participation après", "Décaissement (MAD)",
                     "Produit de cession des DPS (MAD)", "Patrimoine après opération (MAD)"],
                "Il souscrit": [f"{fmt(k / N * 100, 4)} %", f"{fmt((k + nouv) / (N + n) * 100, 4)} %",
                                fmt(nouv * Pe), "0", fmt((k + nouv) * prix_ex)],
                "Il vend ses DPS": [f"{fmt(k / N * 100, 4)} %", f"{fmt(k / (N + n) * 100, 4)} %",
                                    "0", fmt(k * dps), fmt(k * prix_ex + k * dps)]})
            d = dict(S=S, emetteur=S["nom"], N=N, n=n, P0=P0, Pe=Pe, vn=vn, parite=f"1 action nouvelle pour {b} ancienne(s)",
                     montant=montant, aug_nominale=n * vn, prime=n * (Pe - vn), prix_ex=prix_ex, dps=dps, decote=dec,
                     dilution=dilution, tableau=tableau, compare=compare, aut_av=aut, aut_ap=aut_ap, cible=t, bpa_av=bpa_av)
            params = f"{fmt(montant, 0)} MAD, 1 pour {b}, décote de {fmt(dec * 100, 0)} %, autonomie visée {fmt(t * 100, 0)} %"
            out.append(_evaluer("augmentation", d, params, -dilution))
    return out


# ---------------------------------------------------------------- introduction en bourse
def sc_ipo(S, H):
    if S["cote"] is not False:
        return []
    N, vn, cp, tp, dettes, rn = S["N"], S["vn"], S["cp"], S["tp"], S["dettes"], S["rn"]
    ebe = S["rex"] + S["dot"] if S["rex"] is not None and S["dot"] is not None else None
    per_s = H["per_s"] if rn > 0 else None
    out = []
    for dec in (0.10, 0.15, 0.20):
        for flot in (0.15, 0.20, 0.25, 0.30):
            for prim in (0.4, 0.6, 0.8, 1.0):
                r = calcul_ipo(N, vn, cp, tp, dettes, rn, ebe, per_s, H["mult_s"], dec, flot, prim, FRAIS["ipo"], 0.0)
                if r is None or r["prix"] < vn:
                    continue
                tableau = pd.DataFrame({
                    "Indicateur": ["Nombre d'actions", "Capitaux propres (MAD)", "Autonomie financière",
                                   "Endettement (dettes / CP)", "BPA (MAD)", "Part détenue par les actionnaires actuels"],
                    "Avant": [fmt(N, 0), fmt(cp, 0), fmt(cp / tp * 100) + " %", fmt(dettes / cp * 100, 0) + " %", fmt(r["bpa_av"]), "100 %"],
                    "Après": [fmt(r["N_ap"], 0), fmt(r["cp_ap"], 0), fmt(r["aut_ap"] * 100) + " %", fmt(r["end_ap"] * 100, 0) + " %",
                              fmt(r["bpa_ap"]), fmt(r["existants"] * 100) + " %"]})
                d = dict(S=S, emetteur=S["nom"], N=N, vn=vn, tableau=tableau, decote=dec, per_s=per_s, **r)
                params = (f"prix {fmt(r['prix'])} MAD, décote {fmt(dec * 100, 0)} %, flottant {fmt(flot * 100, 0)} %, "
                          f"{fmt(prim * 100, 0)} % d'actions nouvelles")
                out.append(_evaluer("ipo", d, params, r["net"]))
    return out


# ---------------------------------------------------------------- fusion-acquisition
def sc_fa(A, T, H):
    if T is None:
        return []
    if A["cours"]:
        P = A["cours"]
    else:
        vA, _ = valorisation(A, H["per_s"], H["mult_s"])
        if not vA:
            return []
        P = sum(vA.values()) / len(vA) / A["N"]
    A2 = dict(A, P=P)
    taux = A["chf"] / A["dettes"] if A["chf"] and A["dettes"] > 0 else (H["taux_marche"] or 0.04)
    out = []
    for prime in (0.2, 0.3, 0.4):
        for cash in (0.0, 0.25, 0.5, 0.75, 1.0):
            p = dict(per_s=H["per_s"], mult_s=H["mult_s"], prime=prime, pct=1.0, cash=cash, taux=taux,
                     syn=0.0, imp=H["impot"], frais=FRAIS["fa"])
            r = calcul_fa(A2, T, p)
            if r is None:
                return []
            tableau = pd.DataFrame({
                "Indicateur": ["Nombre d'actions", "Résultat net (MAD)", "BPA (MAD)", "Total du bilan (MAD)",
                               "Capitaux propres (MAD)", "Autonomie financière", "Endettement (dettes / CP)",
                               "Part des actionnaires actuels de l'acquéreur"],
                "Acquéreur seul": [fmt(A["N"], 0), fmt(A["rn"], 0), fmt(r["bpa_av"]), fmt(A["tp"], 0), fmt(A["cp"], 0),
                                   fmt(A["cp"] / A["tp"] * 100) + " %", fmt(A["dettes"] / A["cp"] * 100, 0) + " %", "100 %"],
                "Groupe après opération": [fmt(r["N_pf"], 0), fmt(r["rn_pf"], 0), fmt(r["bpa_pf"]), fmt(r["total"], 0),
                                           fmt(r["cp_tot"], 0), fmt(r["aut_pf"] * 100) + " %", fmt(r["end_pf"] * 100, 0) + " %",
                                           fmt(r["det_acq"] * 100) + " %"]})
            d = dict(S=A, acq=A["nom"], cible=T["nom"], pct=1.0, prime=prime, cash=cash, tableau=tableau,
                     per_s=H["per_s"], **r)
            params = f"prix {fmt(r['prix'], 0)} MAD, prime {fmt(prime * 100, 0)} %, {fmt(cash * 100, 0)} % en numéraire"
            out.append(_evaluer("fa", d, params, r["relution"]))
    return out


# ---------------------------------------------------------------- recommandation globale
def analyser(N, N1, info, cible=None):
    S, (H, src) = base(N, info), hypotheses(info)
    T = base(cible[0], cible[1]) if cible else None
    m = diagnostic.metriques(N, N1, info)
    crit = diagnostic.criteres(m, diagnostic.SEUILS_DEFAUT)
    diag = {op: diagnostic.score(crit[op]) for op in NOMS}
    diag["fa"] = min(diag["fa"], 50.0)          # dépend d'une cible : jamais prioritaire sur le profil seul
    scenarios = {"emprunt": classer(sc_emprunt(S, H)), "augmentation": classer(sc_augmentation(S, H)),
                 "ipo": classer(sc_ipo(S, H)), "fa": classer(sc_fa(S, T, H))}
    raisons = {}
    if not scenarios["emprunt"]:
        raisons["emprunt"] = "capacité d'endettement insuffisante : moins d'un titre émissible jusqu'à 140 % d'endettement."
    if not scenarios["augmentation"]:
        raisons["augmentation"] = "l'autonomie financière atteint déjà 50 % : aucun besoin de fonds propres."
    if not scenarios["ipo"]:
        raisons["ipo"] = "société déjà cotée, ou statut de cotation non précisé dans le fichier."
    if not scenarios["fa"]:
        raisons["fa"] = "aucun fichier de société cible chargé."
    cands = [(op, scs[0]) for op, scs in scenarios.items() if scs]
    cands.sort(key=lambda x: (x[1]["rang"], diag[x[0]], x[1]["score"]), reverse=True)
    return dict(S=S, T=T, H=H, src=src, diag=diag, crit=crit, m=m, scenarios=scenarios, raisons=raisons,
                reco=cands[0][0] if cands else None, cands=[c[0] for c in cands])


def table_classement(res):
    """Tableau du classement : les trois clés de tri, dans l'ordre où elles sont appliquées."""
    rows = []
    ordre = {op: i + 1 for i, op in enumerate(res["cands"])}
    for op in NOMS:
        scs = res["scenarios"][op]
        if not scs:
            rows.append({"Rang": "-", "Opération": NOMS[op], "1. Verdict du meilleur scénario": "Non applicable",
                         "2. Score de diagnostic": f"{fmt(res['diag'][op], 0)} %", "3. Score du scénario": "-",
                         "Scénarios évalués": 0})
            continue
        b = scs[0]
        rows.append({"Rang": ordre[op], "Opération": NOMS[op], "1. Verdict du meilleur scénario": b["avis"]["verdict"],
                     "2. Score de diagnostic": f"{fmt(res['diag'][op], 0)} %",
                     "3. Score du scénario": f"{b['avis']['n_ok']} / {b['avis']['n_eval']} = {fmt(b['score'] * 100, 0)} %",
                     "Scénarios évalués": len(scs)})
    t = pd.DataFrame(rows)
    return t.sort_values("Rang", key=lambda c: c.map(lambda v: 99 if v == "-" else v)).reset_index(drop=True)


def phrase_classement(res):
    """Explication en une phrase du choix de l'opération recommandée."""
    if not res["reco"]:
        return "Aucune opération n'est applicable avec les documents chargés."
    c = res["cands"]
    top = c[0]
    b = res["scenarios"][top][0]
    txt = (f"{NOMS[top]} est classée première : son meilleur scénario obtient le verdict « {b['avis']['verdict']} » "
           f"({b['avis']['n_ok']} critères satisfaits sur {b['avis']['n_eval']}) et son profil de diagnostic est de {fmt(res['diag'][top], 0)} %.")
    if len(c) > 1:
        s = res["scenarios"][c[1]][0]
        if s["rang"] == b["rang"]:
            if abs(res["diag"][c[1]] - res["diag"][top]) > 1e-9:
                txt += (f" {NOMS[c[1]]} obtient le même verdict : le départage se fait sur le score de diagnostic "
                        f"({fmt(res['diag'][top], 0)} % contre {fmt(res['diag'][c[1]], 0)} %).")
            elif abs(s["score"] - b["score"]) > 1e-9:
                txt += f" {NOMS[c[1]]} est à égalité sur le diagnostic : le départage se fait sur le score du scénario."
            else:
                txt += (f" {NOMS[c[1]]} est à égalité complète (verdict, diagnostic et score du scénario) : les deux opérations "
                        f"sont pertinentes et le choix dépend de l'objectif de la société (dette ou ouverture du capital).")
        else:
            txt += f" {NOMS[c[1]]} vient ensuite avec un verdict moins favorable (« {s['avis']['verdict']} »)."
    return txt
