import streamlit as st


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=1):
    return fmt(x * 100, d) + " %"


def _compiler(cible_txt, criteres, extra=""):
    evalues = [c for c in criteres if c[0] is not None]
    forces = [c[2] for c in evalues if c[0]]
    vigilances = [c[3] for c in evalues if not c[0]]
    recos = [c[4] for c in evalues if not c[0]]
    bloquants_ko = [c for c in evalues if not c[0] and c[1]]
    verdict = "Réservé" if bloquants_ko else "Favorable sous conditions" if vigilances else "Favorable"
    synthese = (f"Sur la base des états de synthèse et des paramètres retenus, {len(forces)} critère(s) d'analyse sur "
                f"{len(evalues)} sont satisfaits"
                + (f", dont {len(bloquants_ko)} critère(s) déterminant(s) non satisfait(s)." if bloquants_ko else "."))
    if verdict == "Favorable":
        reco = (f"Nous recommandons de procéder à {cible_txt} selon les paramètres simulés, sous réserve de "
                f"l'obtention des autorisations sociales et du visa de l'AMMC.")
    elif verdict == "Favorable sous conditions":
        reco = (f"Nous recommandons de procéder à {cible_txt} sous réserve de traiter les points de vigilance "
                f"ci-dessous avant le lancement, puis d'obtenir les autorisations sociales et le visa de l'AMMC.")
    else:
        reco = (f"Nous recommandons de ne pas lancer {cible_txt} en l'état : au moins un critère déterminant "
                f"n'est pas satisfait. Les ajustements ci-dessous doivent être étudiés avant toute nouvelle simulation.")
    if extra:
        reco += " " + extra
    return dict(verdict=verdict, synthese=synthese, recommandation=reco, forces=forces,
                vigilances=vigilances, recos=recos)


def _emprunt(d):
    marge = d["tre"] - d["y"]
    C = [
        (d["aut_ap"] >= 0.25, True,
         f"L'autonomie financière reste à {pct(d['aut_ap'])} après l'émission.",
         f"L'autonomie financière tombe à {pct(d['aut_ap'])} après l'émission, sous le seuil d'analyse de 25 %.",
         "Réduire le montant de l'émission ou renforcer les fonds propres (augmentation de capital, mise en réserve)."),
        (None if d["couv_ap"] is None else d["couv_ap"] >= 2.5, True,
         f"La couverture des charges financières reste confortable après l'émission ({fmt(d['couv_ap'] or 0)} x).",
         f"La couverture des charges financières tombe à {fmt(d['couv_ap'] or 0)} x, sous le seuil d'analyse de 2,5.",
         "Allonger la durée, réduire le montant ou négocier un taux plus bas pour alléger la charge d'intérêts."),
        (d["end_ap"] <= 1.5, True,
         f"L'endettement reste maîtrisé après l'émission ({pct(d['end_ap'], 0)} des capitaux propres).",
         f"L'endettement atteint {pct(d['end_ap'], 0)} des capitaux propres après l'émission, au-delà du seuil de 150 %.",
         "Abaisser l'endettement visé et compléter le financement par des fonds propres."),
        (marge <= 0.0025, False,
         f"Le coût effectif ({pct(d['tre'], 3)}) est aligné sur le taux de marché (écart de {fmt(marge * 1e4, 0)} pb).",
         f"Le coût effectif ({pct(d['tre'], 3)}) dépasse le taux de marché de {fmt(marge * 1e4, 0)} pb.",
         "Négocier le taux facial ou les frais d'émission avec l'arrangeur."),
        (d["dm"] <= 7, False,
         f"La sensibilité aux taux reste modérée ({fmt(d['dm'])}).",
         f"La sensibilité aux taux est élevée ({fmt(d['dm'])}) : une hausse de 100 pb ferait baisser le prix d'environ {fmt(d['dm'])} %.",
         "Raccourcir la durée ou choisir un amortissement progressif pour réduire la duration."),
        (d["frais"] <= 0.01, False,
         f"Les frais d'émission ({pct(d['frais'])}) restent faibles.",
         f"Les frais d'émission ({pct(d['frais'])}) sont élevés.",
         "Mettre en concurrence les intermédiaires pour réduire les frais."),
    ]
    return _compiler("l'émission obligataire", C)


def _augmentation(d):
    C = [
        (d["aut_ap"] > d["aut_av"], True,
         f"L'opération améliore l'autonomie financière, de {pct(d['aut_av'])} à {pct(d['aut_ap'])}.",
         "L'opération n'améliore pas l'autonomie financière.",
         "Revoir le montant levé ou le prix d'émission."),
        (d["aut_ap"] >= d["cible"] * 0.98, False,
         f"L'objectif d'autonomie de {pct(d['cible'], 0)} est atteint ({pct(d['aut_ap'])}).",
         f"L'objectif d'autonomie de {pct(d['cible'], 0)} n'est pas atteint ({pct(d['aut_ap'])}).",
         "Augmenter le nombre d'actions nouvelles ou réduire la décote pour lever un montant plus élevé."),
        (d["decote"] <= 0.30, True,
         f"La décote d'émission ({pct(d['decote'])}) reste dans une fourchette admissible.",
         f"La décote d'émission ({pct(d['decote'])}) est excessive : elle transfère de la valeur aux souscripteurs.",
         "Relever le prix d'émission pour ramener la décote sous 30 %."),
        (d["decote"] <= 0.20, False,
         f"La décote d'émission ({pct(d['decote'])}) est usuelle.",
         f"La décote d'émission ({pct(d['decote'])}) dépasse 20 % et accentue la perte de valeur des non-souscripteurs.",
         "Réduire la décote ou prévoir un mécanisme de souscription à titre réductible."),
        (d["dilution"] <= 0.25, False,
         f"La dilution des actionnaires qui ne souscrivent pas ({pct(d['dilution'])}) reste limitée.",
         f"La dilution des actionnaires qui ne souscrivent pas ({pct(d['dilution'])}) est importante.",
         "Échelonner l'opération ou en réduire la taille."),
    ]
    extra = (f"Pour préserver le bénéfice par action, les fonds levés doivent générer un rendement annuel d'au moins "
             f"{pct(d['bpa_av'] / d['Pe'])} de leur montant.")
    return _compiler("l'augmentation de capital", C, extra)


def _ipo(d):
    C = [
        (d["net"] > 0, True,
         f"Le produit net pour la société est positif ({fmt(d['net'], 0)} MAD).",
         "Le produit net pour la société est nul ou négatif.",
         "Augmenter la part d'actions nouvelles ou réduire les frais."),
        (d["decote"] <= 0.30, True,
         f"La décote d'introduction ({pct(d['decote'])}) reste admissible.",
         f"La décote d'introduction ({pct(d['decote'])}) est excessive.",
         "Réduire la décote pour ne pas céder trop de valeur aux souscripteurs."),
        (None if not d.get("per_s") else d["per_impl"] <= d["per_s"], True,
         f"Le PER implicite ({fmt(d['per_impl'])}) est inférieur au PER sectoriel ({fmt(d.get('per_s') or 0)}).",
         f"Le PER implicite ({fmt(d['per_impl'])}) dépasse le PER sectoriel ({fmt(d.get('per_s') or 0)}) : le prix paraît élevé.",
         "Revoir la valorisation ou accroître la décote."),
        (d["decote"] <= 0.20, False,
         f"La décote ({pct(d['decote'])}) est dans la pratique courante des introductions.",
         f"La décote ({pct(d['decote'])}) dépasse 20 %.",
         "Calibrer la décote entre 10 % et 20 %."),
        (d["flottant"] >= 0.15, False,
         f"Le flottant de {pct(d['flottant'])} assure une liquidité correcte au titre.",
         f"Le flottant de {pct(d['flottant'])} est faible : liquidité limitée et conditions d'admission à vérifier.",
         "Relever le flottant visé, en le confrontant au minimum exigé par le règlement de la Bourse."),
        (d["dilution"] <= 0.25, False,
         f"La dilution des actionnaires actuels ({pct(d['dilution'])}) reste limitée.",
         f"La dilution des actionnaires actuels ({pct(d['dilution'])}) est importante.",
         "Augmenter la part de cession par rapport aux actions nouvelles."),
        (d["aut_ap"] >= 0.30, False,
         f"L'autonomie financière après introduction ({pct(d['aut_ap'])}) est solide.",
         f"L'autonomie financière après introduction ({pct(d['aut_ap'])}) reste faible.",
         "Orienter davantage le produit vers le désendettement."),
    ]
    extra = f"Le prix d'offre de {fmt(d['prix'])} MAD correspond à un PER implicite de {fmt(d['per_impl'])}."
    return _compiler("l'introduction en bourse", C, extra)


def _fa(d):
    part_gw = d["goodwill"] / d["prix"] if d["prix"] else 0
    C = [
        (d["relution"] >= 0, True,
         f"L'opération est relutive de {pct(d['relution'])} pour le bénéfice par action"
         + (", y compris sans synergies." if d["s_star"] <= 0 else ", grâce aux synergies."),
         f"L'opération est dilutive de {pct(abs(d['relution']))} pour le bénéfice par action.",
         f"Obtenir au moins {fmt(max(d['s_star'], 0), 0)} MAD de synergies annuelles avant impôt, ou négocier un prix ou un financement moins dilutif."),
        (d["end_pf"] <= 2.0, True,
         f"L'endettement du groupe reste soutenable ({pct(d['end_pf'], 0)} des capitaux propres).",
         f"L'endettement du groupe atteint {pct(d['end_pf'], 0)} des capitaux propres, niveau critique.",
         "Réduire la part payée en numéraire ou céder des actifs non stratégiques."),
        (d["end_pf"] <= 1.5, False,
         f"L'endettement du groupe ({pct(d['end_pf'], 0)}) est inférieur à 150 %.",
         f"L'endettement du groupe atteint {pct(d['end_pf'], 0)} des capitaux propres, au-delà du seuil d'analyse de 150 %.",
         "Remplacer une partie du paiement en numéraire par des titres, au prix d'une dilution plus forte."),
        (None if d["couv"] is None else d["couv"] >= 2.5, False,
         f"La couverture des charges financières du groupe ({fmt(d['couv'] or 0)} x) reste confortable.",
         f"La couverture des charges financières du groupe ({fmt(d['couv'] or 0)} x) est inférieure à 2,5.",
         "Négocier le coût de la dette d'acquisition ou en réduire le montant."),
        (d["prime"] <= 0.40, False,
         f"La prime de contrôle ({pct(d['prime'], 0)}) est dans la fourchette usuelle.",
         f"La prime de contrôle ({pct(d['prime'], 0)}) est élevée.",
         "Négocier la prime ou la conditionner à des engagements de performance."),
        (part_gw <= 0.5, False,
         f"L'écart d'acquisition représente {pct(part_gw, 0)} du prix : risque de dépréciation limité.",
         f"L'écart d'acquisition représente {pct(part_gw, 0)} du prix : risque de dépréciation important.",
         "Mener une revue approfondie des actifs identifiables de la cible (due diligence)."),
        (None if not d.get("per_s") or d["per_paye"] is None else d["per_paye"] <= d["per_s"] * 1.25, False,
         f"Le PER payé ({fmt(d['per_paye'] or 0)}) reste proche du multiple sectoriel.",
         f"Le PER payé ({fmt(d['per_paye'] or 0)}) dépasse nettement le multiple sectoriel ({fmt(d.get('per_s') or 0)}).",
         "Justifier le prix par des synergies chiffrées ou renégocier."),
    ]
    extra = f"Le prix de {fmt(d['prix'], 0)} MAD fait ressortir un écart d'acquisition de {fmt(d['goodwill'], 0)} MAD."
    return _compiler("l'acquisition", C, extra)


_BUILDERS = {"emprunt": _emprunt, "augmentation": _augmentation, "ipo": _ipo, "fa": _fa}


def calculer(operation, d):
    return _BUILDERS[operation](d)


def afficher_avis(a):
    st.subheader("Analyse, avis et recommandation")
    msg = f"Avis : {a['verdict']}. {a['synthese']}"
    (st.success if a["verdict"] == "Favorable" else st.warning if a["verdict"] == "Favorable sous conditions" else st.error)(msg)
    if a["forces"]:
        st.markdown("**Points favorables**")
        for t in a["forces"]:
            st.markdown("- " + t)
    if a["vigilances"]:
        st.markdown("**Points de vigilance**")
        for t in a["vigilances"]:
            st.markdown("- " + t)
    st.markdown("**Recommandation**")
    st.write(a["recommandation"])
    if a["recos"]:
        st.markdown("**Conditions et ajustements proposés**")
        for t in a["recos"]:
            st.markdown("- " + t)
    st.caption("Avis établi par règles d'analyse pédagogiques à partir des chiffres saisis : il ne constitue pas un conseil en investissement.")