"""Détail des calculs : pour chaque indicateur, la formule, l'application numérique, le résultat et sa lecture."""
import pandas as pd


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=2):
    return fmt(x * 100, d) + " %"


def L(bloc, ind, formule, appli, res, lecture):
    return dict(Bloc=bloc, Indicateur=ind, Formule=formule, Application=appli, Résultat=res, Lecture=lecture)


def _emprunt(d):
    S = d["S"]
    cible = d.get("cible")
    r = []
    if cible:
        r.append(L("Montant", "Capacité d'emprunt", "cible × capitaux propres − dettes de financement",
                   f"{fmt(cible, 1)} × {fmt(S['cp'], 0)} − {fmt(S['dettes'], 0)}", fmt(cible * S["cp"] - S["dettes"], 0) + " MAD",
                   "Montant que la société peut ajouter à sa dette pour atteindre le niveau d'endettement visé."))
    r += [
        L("Montant", "Montant émis", "capacité arrondie à un nombre entier de titres", f"titres de {fmt(d['vn'], 0)} MAD",
          fmt(d["N"], 0) + " MAD", "Le nombre de titres est entier : le montant est arrondi à la baisse."),
        L("Coût", "Taux facial", "charges financières / dettes de financement",
          f"{fmt(S['chf'], 0)} / {fmt(S['dettes'], 0)}" if S.get("chf") and S.get("dettes") else "taux de marché retenu",
          pct(d["c"]), "Coût moyen actuel de la dette, utilisé comme coupon de l'émission."),
        L("Coût", "Taux de rendement actuariel brut", "taux r tel que montant = Σ flux_k / (1 + r)^k",
          f"{fmt(d['N'], 0)} = Σ flux_k / (1 + r)^k", pct(d["tra"], 3), "Rendement offert à l'investisseur (hors frais)."),
        L("Coût", "Taux de rendement effectif (coût pour l'émetteur)", "même équation, avec le montant net des frais",
          f"{fmt(d['N'] * (1 - d['frais']), 0)} = Σ flux_k / (1 + r)^k", pct(d["tre"], 3), "Coût réel supporté par l'émetteur frais compris."),
        L("Coût", "Intérêts totaux", "Σ intérêts de l'échéancier", f"{d['n']} échéance(s)", fmt(d["interets"], 0) + " MAD",
          "Charge financière cumulée sur la durée de vie de l'emprunt."),
        L("Risque de taux", "Valeur actuelle au taux de marché", "Σ flux_k / (1 + y)^k", f"y = {pct(d['y'], 3)}", fmt(d["vp_pct"]) + " % du nominal",
          "Prix théorique d'un titre au taux de marché."),
        L("Risque de taux", "Duration de Macaulay", "Σ k × flux_k / (1 + y)^k / valeur actuelle", f"y = {pct(d['y'], 3)}",
          fmt(d["dur"]) + " ans", "Durée moyenne de récupération des flux : plus elle est longue, plus le prix est sensible."),
        L("Risque de taux", "Duration modifiée", "duration / (1 + y)", f"{fmt(d['dur'])} / (1 + {pct(d['y'], 3)})", fmt(d["dm"]),
          f"Une hausse de 1 % des taux fait baisser le prix d'environ {fmt(d['dm'])} %."),
        L("Risque de taux", "Convexité", "Σ flux_k × k × (k + 1) / (1 + y)^(k + 2) / valeur actuelle", "même flux", fmt(d["conv"]),
          "Corrige l'estimation linéaire de la duration pour les variations importantes."),
        L("Structure financière", "Autonomie après émission", "capitaux propres / (total passif + émission)",
          f"{fmt(S['cp'], 0)} / ({fmt(S['tp'], 0)} + {fmt(d['N'], 0)})", pct(d["aut_ap"]), "Part des fonds propres dans le financement total."),
        L("Structure financière", "Endettement après émission", "(dettes + émission) / capitaux propres",
          f"({fmt(S['dettes'], 0)} + {fmt(d['N'], 0)}) / {fmt(S['cp'], 0)}", pct(d["end_ap"], 0), "Poids de la dette rapporté aux fonds propres."),
    ]
    if d["couv_ap"] is not None:
        r.append(L("Structure financière", "Couverture des intérêts après émission", "REX / (charges financières + émission × taux facial)",
                   f"{fmt(S['rex'], 0)} / ({fmt(S['chf'], 0)} + {fmt(d['N'], 0)} × {pct(d['c'])})", fmt(d["couv_ap"]) + " x",
                   "Nombre de fois que le résultat d'exploitation couvre les intérêts."))
    return r


def _augmentation(d):
    S = d["S"]
    return [
        L("Montant", "Besoin de fonds propres", "(cible × total passif − capitaux propres) / (1 − cible)",
          f"({fmt(d['cible'], 2)} × {fmt(S['tp'], 0)} − {fmt(S['cp'], 0)}) / (1 − {fmt(d['cible'], 2)})",
          fmt((d["cible"] * S["tp"] - S["cp"]) / (1 - d["cible"]), 0) + " MAD", "Montant à lever pour atteindre l'autonomie visée."),
        L("Prix", "Prix d'émission", "cours × (1 − décote)", f"{fmt(d['P0'])} × (1 − {pct(d['decote'], 0)})", fmt(d["Pe"]) + " MAD",
          "Prix auquel les actionnaires souscrivent."),
        L("Prix", "Parité", "arrondi (N × prix d'émission / besoin)", f"{fmt(d['N'], 0)} × {fmt(d['Pe'])} / besoin", d["parite"],
          "Nombre d'actions anciennes nécessaires pour souscrire une action nouvelle."),
        L("Prix", "Actions nouvelles", "N / parité", f"{fmt(d['N'], 0)} / parité", fmt(d["n"], 0), "Nombre d'actions créées."),
        L("Prix", "Montant levé", "actions nouvelles × prix d'émission", f"{fmt(d['n'], 0)} × {fmt(d['Pe'])}", fmt(d["montant"], 0) + " MAD", ""),
        L("Prix", "Prix théorique ex-droit", "(N × cours + n × prix d'émission) / (N + n)",
          f"({fmt(d['N'], 0)} × {fmt(d['P0'])} + {fmt(d['n'], 0)} × {fmt(d['Pe'])}) / {fmt(d['N'] + d['n'], 0)}", fmt(d["prix_ex"]) + " MAD",
          "Cours attendu après détachement du droit."),
        L("Prix", "Valeur du droit préférentiel (DPS)", "cours − prix ex-droit", f"{fmt(d['P0'])} − {fmt(d['prix_ex'])}", fmt(d["dps"]) + " MAD",
          "Valeur du droit : compense l'actionnaire qui ne souscrit pas."),
        L("Actionnaires", "Dilution", "n / (N + n)", f"{fmt(d['n'], 0)} / {fmt(d['N'] + d['n'], 0)}", pct(d["dilution"]),
          "Part du capital détenue par les nouveaux titres."),
        L("Rentabilité", "BPA après opération (résultat constant)", "résultat net / (N + n)", f"{fmt(S['rn'], 0)} / {fmt(d['N'] + d['n'], 0)}",
          fmt(S["rn"] / (d["N"] + d["n"])) + " MAD", f"BPA avant : {fmt(d['bpa_av'])} MAD."),
        L("Structure financière", "Autonomie après", "(CP + montant) / (total passif + montant)",
          f"({fmt(S['cp'], 0)} + {fmt(d['montant'], 0)}) / ({fmt(S['tp'], 0)} + {fmt(d['montant'], 0)})", pct(d["aut_ap"]),
          f"Autonomie avant : {pct(d['aut_av'])}."),
    ]


def _ipo(d):
    r = []
    for k, v in d["vals"].items():
        r.append(L("Valorisation", k, "multiple sectoriel × agrégat (résultat ou EBE)", "voir hypothèses", fmt(v, 0) + " MAD", "Valeur d'entreprise ou des fonds propres selon la méthode."))
    r += [
        L("Valorisation", "Valeur de référence", "moyenne des méthodes", f"{len(d['vals'])} méthode(s)", fmt(d["v_ref"], 0) + " MAD", ""),
        L("Prix", "Prix de référence par action", "valeur de référence / nombre d'actions", f"{fmt(d['v_ref'], 0)} / {fmt(d['N'], 0)}", fmt(d["p_ref"]) + " MAD", ""),
        L("Prix", "Prix d'offre", "prix de référence × (1 − décote)", f"{fmt(d['p_ref'])} × (1 − {pct(d['decote'], 0)})", fmt(d["prix"]) + " MAD",
          "La décote d'introduction rend l'offre attractive."),
        L("Offre", "Actions offertes", "flottant × N / (1 − flottant × part nouvelle)", "voir paramètres", fmt(d["X"], 0),
          f"dont {fmt(d['n_new'], 0)} nouvelles et {fmt(d['n_cess'], 0)} cédées."),
        L("Offre", "Produit brut", "actions offertes × prix", f"{fmt(d['X'], 0)} × {fmt(d['prix'])}", fmt(d["brut"], 0) + " MAD", ""),
        L("Offre", "Produit net pour la société", "actions nouvelles × prix − frais", f"{fmt(d['prim_brut'], 0)} − {fmt(d['frais_mad'], 0)}", fmt(d["net"], 0) + " MAD",
          "Somme effectivement reçue par l'émetteur."),
        L("Indicateurs", "PER implicite", "prix / BPA", f"{fmt(d['prix'])} / {fmt(d['bpa_av'])}", fmt(d["per_impl"]), "Comparé au PER sectoriel."),
        L("Indicateurs", "Flottant", "actions offertes / actions après opération", f"{fmt(d['X'], 0)} / {fmt(d['N_ap'], 0)}", pct(d["flottant"]), "Liquidité du titre."),
        L("Indicateurs", "Dilution", "actions nouvelles / actions après", f"{fmt(d['n_new'], 0)} / {fmt(d['N_ap'], 0)}", pct(d["dilution"]), ""),
        L("Structure financière", "Autonomie après", "(CP + produit net) / (total passif + produit net)", "", pct(d["aut_ap"]), ""),
    ]
    return r


def _fa(d):
    r = []
    for k, v in d["vals"].items():
        r.append(L("Valorisation de la cible", k, "multiple sectoriel × agrégat", "voir hypothèses", fmt(v, 0) + " MAD", ""))
    r += [
        L("Valorisation de la cible", "Valeur de référence", "moyenne des méthodes", "", fmt(d["v_auto"], 0) + " MAD", ""),
        L("Prix", "Valeur à 100 % avec prime", "valeur × (1 + prime)", f"{fmt(d['v_auto'], 0)} × (1 + {pct(d['prime'], 0)})", fmt(d["v100"], 0) + " MAD", "Prime de contrôle payée aux vendeurs."),
        L("Prix", "Prix payé", "valeur à 100 % × part acquise", "100 %", fmt(d["prix"], 0) + " MAD", ""),
        L("Financement", "Dette d'acquisition", "part en numéraire × prix + frais", f"{pct(d['cash'], 0)} × {fmt(d['prix'], 0)} + {fmt(d['frais'], 0)}", fmt(d["dette_new"], 0) + " MAD", ""),
        L("Financement", "Actions émises", "(1 − numéraire) × prix / cours de l'acquéreur", "", fmt(d["n_new"], 0), "Actions remises aux vendeurs."),
        L("Rentabilité", "BPA pro forma", "résultat net pro forma / actions pro forma", f"{fmt(d['rn_pf'], 0)} / {fmt(d['N_pf'], 0)}", fmt(d["bpa_pf"]) + " MAD", f"BPA avant : {fmt(d['bpa_av'])} MAD."),
        L("Rentabilité", "Relution (dilution) du BPA", "BPA pro forma / BPA avant − 1", f"{fmt(d['bpa_pf'])} / {fmt(d['bpa_av'])} − 1", pct(d["relution"]), ""),
        L("Rentabilité", "Synergies de neutralité", "synergies avant impôt qui annulent la dilution", "", fmt(max(d["s_star"], 0), 0) + " MAD", "Seuil de synergies annuelles à atteindre."),
        L("Bilan", "Goodwill", "prix payé − quote-part de la situation nette", "", fmt(d["goodwill"], 0) + " MAD", "Survaleur à inscrire à l'actif."),
        L("Bilan", "Endettement pro forma", "dettes pro forma / capitaux propres pro forma", f"{fmt(d['dettes_pf'], 0)} / {fmt(d['cp_tot'], 0)}", pct(d["end_pf"], 0), ""),
    ]
    return r


_B = {"emprunt": _emprunt, "augmentation": _augmentation, "ipo": _ipo, "fa": _fa}


def calculs(op, d):
    return pd.DataFrame(_B[op](d))
