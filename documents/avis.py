"""Avis et recommandation sur un scénario : chaque critère est affiché avec sa règle, sa valeur et son poids."""
import pandas as pd
import streamlit as st


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=1):
    return fmt(x * 100, d) + " %"


def K(libelle, regle, valeur, seuil, ok, bloquant, fort, vigil, reco):
    return dict(libelle=libelle, regle=regle, valeur=valeur, seuil=seuil, ok=ok, bloquant=bloquant,
                fort=fort, vigil=vigil, reco=reco)


def _compiler(criteres, synthese, objet):
    ev = [c for c in criteres if c["ok"] is not None]
    forces = [c["fort"] for c in ev if c["ok"]]
    vig = [c["vigil"] for c in ev if not c["ok"]]
    recos = [c["reco"] for c in ev if not c["ok"]]
    bl = [c for c in ev if not c["ok"] and c["bloquant"]]
    verdict = "Réservé" if bl else "Favorable sous conditions" if vig else "Favorable"
    n_ok, n_ev = len(forces), len(ev)
    if verdict == "Favorable":
        reco = f"Nous recommandons de retenir ce scénario : {objet}. Les {n_ev} critères évalués sont satisfaits."
    elif verdict == "Favorable sous conditions":
        reco = (f"Nous recommandons ce scénario sous réserve de lever les points de vigilance ({len(vig)} sur {n_ev} critères) : "
                + " ".join(recos))
    else:
        reco = ("Nous ne recommandons pas ce scénario en l'état : " + " ".join(c["vigil"] for c in bl)
                + " Il convient de le réajuster ou de retenir un autre scénario.")
    return dict(verdict=verdict, synthese=synthese, recommandation=reco, forces=forces, vigilances=vig, recos=recos,
                criteres=criteres, n_ok=n_ok, n_eval=n_ev, score=(n_ok / n_ev if n_ev else 0.0),
                nb_bloquants=len(bl))


def _emprunt(d):
    marge = d["tre"] - d["y"]
    couv = d["couv_ap"]
    C = [K("Autonomie après émission", "Capitaux propres / (total passif + émission) ≥ 25 %", pct(d["aut_ap"]), "≥ 25 %",
           d["aut_ap"] >= 0.25, True,
           f"L'autonomie financière resterait à {pct(d['aut_ap'])}, au-dessus du plancher de 25 %.",
           f"L'autonomie financière tomberait à {pct(d['aut_ap'])}, sous le plancher de 25 %.",
           "Réduire le montant émis ou renforcer les fonds propres."),
         K("Couverture des intérêts après émission", "REX / (charges financières + intérêts nouveaux) ≥ 2,5 x",
           "non calculable" if couv is None else f"{fmt(couv)} x", "≥ 2,5 x", None if couv is None else couv >= 2.5, True,
           f"La couverture des intérêts resterait à {fmt(couv or 0)} x.",
           f"La couverture des intérêts passerait à {fmt(couv or 0)} x, sous 2,5 x.",
           "Allonger la maturité ou choisir un amortissement différé pour alléger le service de la dette."),
         K("Endettement après émission", "(Dettes + émission) / capitaux propres ≤ 150 %", pct(d["end_ap"], 0), "≤ 150 %",
           d["end_ap"] <= 1.5, True,
           f"L'endettement serait de {pct(d['end_ap'], 0)} des capitaux propres.",
           f"L'endettement atteindrait {pct(d['end_ap'], 0)} des capitaux propres, au-delà de 150 %.",
           "Réduire le montant de l'émission."),
         K("Coût effectif vs marché", "Taux de rendement à l'émission − taux de marché ≤ 25 pb",
           f"{pct(d['tre'], 3)} contre {pct(d['y'], 3)} ({fmt(marge * 1e4, 0)} pb)", "≤ 25 pb", marge <= 0.0025, False,
           f"Le coût effectif ({pct(d['tre'], 3)}) reste proche du taux de marché.",
           f"Le coût effectif ({pct(d['tre'], 3)}) dépasse le taux de marché de {fmt(marge * 1e4, 0)} pb.",
           "Négocier le spread ou réduire les frais d'émission."),
         K("Sensibilité aux taux", "Duration modifiée ≤ 7", fmt(d["dm"]), "≤ 7", d["dm"] <= 7, False,
           f"La sensibilité aux taux est modérée (duration modifiée {fmt(d['dm'])}).",
           f"La duration modifiée de {fmt(d['dm'])} expose l'émission aux variations de taux.",
           "Privilégier un amortissement progressif pour réduire la duration."),
         K("Frais d'émission", "Frais / montant ≤ 1 %", pct(d["frais"]), "≤ 1 %", d["frais"] <= 0.01, False,
           f"Les frais d'émission ({pct(d['frais'])}) sont modestes.", f"Les frais d'émission ({pct(d['frais'])}) sont élevés.",
           "Mettre en concurrence les conseils et le syndicat de placement.")]
    obj = f"émission de {fmt(d['N'], 0)} MAD sur {d['n']} ans ({d['mode'].lower()})"
    syn = (f"L'émission de {fmt(d['N'], 0)} MAD sur {d['n']} ans ({d['mode'].lower()}) au taux facial de {pct(d['c'], 2)} revient à "
           f"un coût effectif de {pct(d['tre'], 3)} et une duration de {fmt(d['dur'])} ans.")
    return _compiler(C, syn, obj)


def _augmentation(d):
    C = [K("Renforcement de l'autonomie", "Autonomie après > autonomie avant", f"{pct(d['aut_av'])} → {pct(d['aut_ap'])}", "hausse",
           d["aut_ap"] > d["aut_av"], True,
           f"L'autonomie progresse de {pct(d['aut_av'])} à {pct(d['aut_ap'])}.", "L'autonomie ne progresse pas.",
           "Augmenter le montant de l'opération."),
         K("Objectif d'autonomie atteint", "Autonomie après ≥ 98 % de la cible", f"{pct(d['aut_ap'])} pour une cible de {pct(d['cible'], 0)}",
           f"≥ {pct(d['cible'] * 0.98)}", d["aut_ap"] >= d["cible"] * 0.98, False,
           f"La cible d'autonomie de {pct(d['cible'], 0)} est atteinte.", "La cible d'autonomie n'est pas atteinte.",
           "Relever le montant levé."),
         K("Décote maximale admissible", "Décote sur le cours ≤ 30 %", pct(d["decote"]), "≤ 30 %", d["decote"] <= 0.30, True,
           f"La décote de {pct(d['decote'])} est admissible.", f"La décote de {pct(d['decote'])} est excessive.",
           "Réduire la décote."),
         K("Décote attractive mais mesurée", "Décote ≤ 20 %", pct(d["decote"]), "≤ 20 %", d["decote"] <= 0.20, False,
           "La décote reste mesurée.", "La décote dépasse 20 % : transfert de valeur vers les souscripteurs.",
           "Rapprocher le prix d'émission du cours."),
         K("Dilution", "Actions nouvelles / actions totales ≤ 25 %", pct(d["dilution"]), "≤ 25 %", d["dilution"] <= 0.25, False,
           f"La dilution ({pct(d['dilution'])}) est acceptable.", f"La dilution ({pct(d['dilution'])}) est importante.",
           "Réduire le nombre d'actions nouvelles ou augmenter le prix d'émission.")]
    obj = f"levée de {fmt(d['montant'], 0)} MAD ({d['parite']}, décote {pct(d['decote'], 0)})"
    syn = (f"La levée de {fmt(d['montant'], 0)} MAD ({d['parite']}) à {fmt(d['Pe'])} MAD fait passer l'autonomie de {pct(d['aut_av'])} à "
           f"{pct(d['aut_ap'])} ; le BPA à résultat constant passe de {fmt(d['bpa_av'])} à {fmt(d['bpa_av'] * (1 - d['dilution']))} MAD.")
    return _compiler(C, syn, obj)


def _ipo(d):
    ps = d.get("per_s")
    C = [K("Produit net positif", "Produit net de l'augmentation de capital > 0", f"{fmt(d['net'], 0)} MAD", "> 0", d["net"] > 0, True,
           f"Le produit net de {fmt(d['net'], 0)} MAD finance la société.", "Le produit net est nul ou négatif.",
           "Accroître la part d'actions nouvelles."),
         K("Décote d'introduction admissible", "Décote ≤ 30 %", pct(d["decote"]), "≤ 30 %", d["decote"] <= 0.30, True,
           f"La décote d'introduction ({pct(d['decote'])}) est admissible.", "La décote d'introduction est excessive.",
           "Réduire la décote."),
         K("Multiple implicite ≤ secteur", "PER implicite ≤ PER sectoriel", f"{fmt(d['per_impl'])} contre {fmt(ps or 0)}",
           "≤ PER sectoriel", None if not ps else d["per_impl"] <= ps, True,
           "Le PER implicite est inférieur à celui du secteur.", "Le PER implicite dépasse celui du secteur.",
           "Abaisser le prix d'offre."),
         K("Décote attractive", "Décote ≤ 20 %", pct(d["decote"]), "≤ 20 %", d["decote"] <= 0.20, False,
           "La décote est mesurée.", "La décote dépasse 20 %.", "Réduire la décote."),
         K("Flottant suffisant", "Flottant ≥ 15 %", pct(d["flottant"]), "≥ 15 %", d["flottant"] >= 0.15, False,
           f"Le flottant ({pct(d['flottant'])}) assure la liquidité du titre.", "Le flottant est insuffisant pour la liquidité.",
           "Relever la taille de l'offre."),
         K("Dilution", "Dilution ≤ 25 %", pct(d["dilution"]), "≤ 25 %", d["dilution"] <= 0.25, False,
           f"La dilution ({pct(d['dilution'])}) est acceptable.", f"La dilution ({pct(d['dilution'])}) est importante.",
           "Réduire la part d'actions nouvelles."),
         K("Autonomie après opération", "Autonomie après ≥ 30 %", pct(d["aut_ap"]), "≥ 30 %", d["aut_ap"] >= 0.30, False,
           f"L'autonomie après opération ({pct(d['aut_ap'])}) est solide.", "L'autonomie reste inférieure à 30 %.",
           "Augmenter la part d'actions nouvelles.")]
    obj = f"introduction à {fmt(d['prix'])} MAD l'action"
    syn = (f"Prix d'offre de {fmt(d['prix'])} MAD (PER implicite {fmt(d['per_impl'])}), produit net de {fmt(d['net'], 0)} MAD, "
           f"flottant de {pct(d['flottant'])} et autonomie portée à {pct(d['aut_ap'])}.")
    return _compiler(C, syn, obj)


def _fa(d):
    part_gw = d["goodwill"] / d["prix"] if d["prix"] else 0
    ps = d.get("per_s")
    pp = d["per_paye"]
    C = [K("Relution du BPA", "BPA pro forma ≥ BPA avant", pct(d["relution"]), "≥ 0 %", d["relution"] >= 0, True,
           f"L'opération est relutive de {pct(d['relution'])}.",
           f"L'opération dilue le BPA de {pct(abs(d['relution']))}.",
           f"Obtenir au moins {fmt(max(d['s_star'], 0), 0)} MAD de synergies annuelles avant impôt (seuil de neutralité)."),
         K("Endettement pro forma maximal", "Dettes / CP pro forma ≤ 200 %", pct(d["end_pf"], 0), "≤ 200 %", d["end_pf"] <= 2.0, True,
           f"L'endettement pro forma ({pct(d['end_pf'], 0)}) reste supportable.", f"L'endettement pro forma ({pct(d['end_pf'], 0)}) est excessif.",
           "Financer davantage par émission d'actions."),
         K("Endettement pro forma prudent", "Dettes / CP pro forma ≤ 150 %", pct(d["end_pf"], 0), "≤ 150 %", d["end_pf"] <= 1.5, False,
           "L'endettement pro forma est prudent.", "L'endettement pro forma dépasse 150 %.", "Réduire la part payée en numéraire."),
         K("Couverture des intérêts pro forma", "Couverture ≥ 2,5 x", "non calculable" if d["couv"] is None else f"{fmt(d['couv'])} x", "≥ 2,5 x",
           None if d["couv"] is None else d["couv"] >= 2.5, False,
           f"La couverture des intérêts pro forma ({fmt(d['couv'] or 0)} x) est confortable.", f"La couverture pro forma ({fmt(d['couv'] or 0)} x) est insuffisante.",
           "Réduire la dette d'acquisition."),
         K("Prime de contrôle", "Prime ≤ 40 %", pct(d["prime"], 0), "≤ 40 %", d["prime"] <= 0.40, False,
           f"La prime de contrôle ({pct(d['prime'], 0)}) est raisonnable.", "La prime de contrôle est élevée.", "Négocier le prix."),
         K("Poids du goodwill", "Goodwill / prix payé ≤ 50 %", pct(part_gw, 0), "≤ 50 %", part_gw <= 0.5, False,
           "Le goodwill reste modéré.", "Le goodwill pèse plus de 50 % du prix : risque de dépréciation.", "Réexaminer le prix."),
         K("Multiple payé", "PER payé ≤ 1,25 × PER sectoriel", "non calculable" if pp is None else fmt(pp),
           "≤ " + fmt((ps or 0) * 1.25), None if not ps or pp is None else pp <= ps * 1.25, False,
           f"Le PER payé ({fmt(pp or 0)}) est cohérent avec le secteur.", f"Le PER payé ({fmt(pp or 0)}) dépasse nettement celui du secteur.",
           "Réduire la prime offerte.")]
    obj = f"acquisition de {d['cible']} pour {fmt(d['prix'], 0)} MAD"
    syn = (f"Prix de {fmt(d['prix'], 0)} MAD (prime {pct(d['prime'], 0)}), relution du BPA de {pct(d['relution'])}, "
           f"goodwill de {fmt(d['goodwill'], 0)} MAD et endettement pro forma de {pct(d['end_pf'], 0)}.")
    return _compiler(C, syn, obj)


_B = {"emprunt": _emprunt, "augmentation": _augmentation, "ipo": _ipo, "fa": _fa}


def calculer(operation, d):
    return _B[operation](d)


def tableau_criteres(a):
    rows = []
    for c in a["criteres"]:
        etat = "Non évaluable" if c["ok"] is None else ("Satisfait" if c["ok"] else "Non satisfait")
        rows.append({"Critère": c["libelle"], "Règle": c["regle"], "Valeur": c["valeur"], "Seuil": c["seuil"],
                     "Résultat": etat, "Nature": "Bloquant" if c["bloquant"] else "Vigilance"})
    return pd.DataFrame(rows)


def explication_score(a):
    return (f"Score du scénario = critères satisfaits / critères évalués = {a['n_ok']} / {a['n_eval']} = {fmt(a['score'] * 100, 0)} %. "
            f"Verdict : « Favorable » si tout est satisfait ; « Favorable sous conditions » si seuls des critères de vigilance échouent ; "
            f"« Réservé » dès qu'un critère bloquant échoue ({a['nb_bloquants']} critère(s) bloquant(s) non satisfait(s) ici).")


def afficher_avis(a):
    st.markdown("#### Avis et recommandation")
    f = {"Favorable": st.success, "Favorable sous conditions": st.warning, "Réservé": st.error}[a["verdict"]]
    f(f"Avis : {a['verdict']}. {a['synthese']}")
    st.write(a["recommandation"])
    st.markdown("**Comment l'avis est calculé**")
    st.dataframe(tableau_criteres(a))
    st.caption(explication_score(a))
