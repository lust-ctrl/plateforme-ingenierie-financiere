"""Diagnostic financier : quelle opération le profil de la société justifie-t-il ?

Chaque critère est une règle explicite (valeur mesurée, seuil, poids) ; le score d'une opération
est la part pondérée des critères satisfaits. Rien n'est « boîte noire » : tout est affiché.
"""
import pandas as pd
import streamlit as st

SEUILS_DEFAUT = {"aut_min": 30.0, "aut_haut": 40.0, "endet_max": 100.0, "endet_haut": 150.0,
                 "couv_min": 3.0, "couv_bas": 2.5, "couv_acq": 4.0, "lev_max": 3.5, "lev_acq": 2.5, "roe_min": 10.0}
NOMS = {"emprunt": "Emprunt obligataire", "augmentation": "Augmentation de capital",
        "ipo": "Introduction en bourse", "fa": "Fusion-acquisition (acquéreur)"}


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def _v(d, k):
    x = d.get(k)
    return None if x is None or pd.isna(x) else float(x)


def metriques(N, N1, info):
    cp, tp, dettes, rn = (_v(N, k) for k in ("cp", "total_passif", "dettes_fin", "rn"))
    rex, chf, dot, rn1 = _v(N, "rex"), _v(N, "ch_fin"), _v(N, "dotations"), _v(N1, "rn")
    ebitda = rex + dot if rex is not None and dot is not None else None
    cote = str(info.get("Société cotée (Oui/Non)", "")).strip().lower()
    return {"aut": cp / tp, "endet": dettes / cp, "roe": rn / cp, "rn": rn, "cp": cp, "tp": tp, "dettes": dettes,
            "couv": rex / chf if rex is not None and chf else None,
            "lev": dettes / ebitda if ebitda and ebitda > 0 else None,
            "croiss": (rn - rn1) / abs(rn1) if rn1 else None,
            "cote": True if cote.startswith("o") else False if cote.startswith("n") else None}


def _c(libelle, regle, valeur, seuil, ok, poids, pourquoi):
    return dict(libelle=libelle, regle=regle, valeur=valeur, seuil=seuil, ok=ok, poids=poids, pourquoi=pourquoi)


def _fmt_v(v, kind):
    if v is None:
        return "non calculable"
    return {"pct": f"{fmt(v * 100, 1)} %", "x": f"{fmt(v)} x", "bool": "Oui" if v else "Non"}[kind]


def criteres(m, s):
    aut, end, roe = m["aut"], m["endet"], m["roe"]
    couv, lev = m["couv"], m["lev"]
    cote = m["cote"]
    cr = []

    def sup(a, b):
        return None if a is None else a >= b

    def inf(a, b):
        return None if a is None else a < b

    emp = [
        _c("Autonomie financière", "Capitaux propres / total passif ≥ seuil", _fmt_v(aut, "pct"), f"≥ {fmt(s['aut_min'], 0)} %",
           aut * 100 >= s["aut_min"], 2, "Des fonds propres solides rassurent les prêteurs et limitent la prime de risque demandée."),
        _c("Endettement", "Dettes de financement / capitaux propres ≤ seuil", _fmt_v(end, "pct"), f"≤ {fmt(s['endet_max'], 0)} %",
           end * 100 <= s["endet_max"], 2, "Un endettement modéré laisse une capacité d'emprunt disponible."),
        _c("Couverture des charges financières", "Résultat d'exploitation / charges financières ≥ seuil", _fmt_v(couv, "x"),
           f"≥ {fmt(s['couv_min'])} x", sup(couv, s["couv_min"]), 2, "Les intérêts doivent être couverts plusieurs fois par le résultat d'exploitation."),
        _c("Levier d'endettement", "Dettes / EBE ≤ seuil", _fmt_v(lev, "x"), f"≤ {fmt(s['lev_max'])} x",
           None if lev is None else lev <= s["lev_max"], 1, "Mesure le nombre d'années d'EBE nécessaires pour rembourser la dette."),
        _c("Résultat net positif", "Résultat net > 0", _fmt_v(m["rn"] > 0, "bool"), "Oui", m["rn"] > 0, 1,
           "Une société bénéficiaire peut assurer le service de la dette."),
    ]
    aug = [
        _c("Autonomie à renforcer", "Autonomie financière < seuil", _fmt_v(aut, "pct"), f"< {fmt(s['aut_min'], 0)} %",
           aut * 100 < s["aut_min"], 2, "Une autonomie faible justifie un renforcement des fonds propres."),
        _c("Endettement élevé", "Dettes / capitaux propres > seuil", _fmt_v(end, "pct"), f"> {fmt(s['endet_haut'], 0)} %",
           end * 100 > s["endet_haut"], 2, "Un endettement élevé limite le recours à une dette supplémentaire."),
        _c("Couverture des intérêts fragile", "Couverture < seuil", _fmt_v(couv, "x"), f"< {fmt(s['couv_bas'])} x",
           inf(couv, s["couv_bas"]), 1, "Une couverture faible rend l'emprunt risqué."),
        _c("Société cotée", "Cotation à la Bourse de Casablanca", _fmt_v(cote, "bool"), "Oui", cote, 1,
           "Le droit préférentiel de souscription se négocie sur un marché organisé."),
        _c("Résultat net positif", "Résultat net > 0", _fmt_v(m["rn"] > 0, "bool"), "Oui", m["rn"] > 0, 1,
           "Les investisseurs souscrivent plus volontiers à une société bénéficiaire."),
    ]
    ipo = [
        _c("Société non cotée", "Pas de cotation actuelle", _fmt_v(None if cote is None else not cote, "bool"), "Oui",
           None if cote is None else not cote, 3, "L'introduction en bourse suppose que la société ne soit pas encore cotée."),
        _c("Résultat net positif", "Résultat net > 0", _fmt_v(m["rn"] > 0, "bool"), "Oui", m["rn"] > 0, 2,
           "Un historique bénéficiaire est exigé pour valoriser et placer les titres."),
        _c("Croissance du résultat", "Résultat N > résultat N-1", _fmt_v(m["croiss"], "pct") if m["croiss"] is not None else "non calculable",
           "> 0 %", None if m["croiss"] is None else m["croiss"] > 0, 1, "La croissance justifie une valorisation par multiples."),
        _c("Rentabilité des capitaux propres", "RN / capitaux propres ≥ seuil", _fmt_v(roe, "pct"), f"≥ {fmt(s['roe_min'], 0)} %",
           roe * 100 >= s["roe_min"], 1, "Une bonne rentabilité soutient le prix d'offre."),
        _c("Autonomie financière", "Autonomie ≥ seuil", _fmt_v(aut, "pct"), f"≥ {fmt(s['aut_min'], 0)} %",
           aut * 100 >= s["aut_min"], 1, "Une structure financière saine facilite le visa et le placement."),
    ]
    fa = [
        _c("Autonomie élevée", "Autonomie ≥ seuil acquéreur", _fmt_v(aut, "pct"), f"≥ {fmt(s['aut_haut'], 0)} %",
           aut * 100 >= s["aut_haut"], 2, "L'acquéreur doit pouvoir absorber la dette de l'acquisition."),
        _c("Couverture des intérêts solide", "Couverture ≥ seuil acquéreur", _fmt_v(couv, "x"), f"≥ {fmt(s['couv_acq'])} x",
           sup(couv, s["couv_acq"]), 2, "Le financement de l'acquisition alourdit les intérêts."),
        _c("Levier faible", "Dettes / EBE ≤ seuil acquéreur", _fmt_v(lev, "x"), f"≤ {fmt(s['lev_acq'])} x",
           None if lev is None else lev <= s["lev_acq"], 1, "Un levier faible laisse de la marge pour s'endetter."),
        _c("Résultat net positif", "Résultat net > 0", _fmt_v(m["rn"] > 0, "bool"), "Oui", m["rn"] > 0, 1,
           "L'acquéreur doit être rentable."),
        _c("Rentabilité des capitaux propres", "RN / capitaux propres ≥ seuil", _fmt_v(roe, "pct"), f"≥ {fmt(s['roe_min'], 0)} %",
           roe * 100 >= s["roe_min"], 1, "Une rentabilité élevée traduit une capacité à créer de la valeur."),
    ]
    return {"emprunt": emp, "augmentation": aug, "ipo": ipo, "fa": fa}


def score(crit):
    pris = [(c["ok"], c["poids"]) for c in crit if c["ok"] is not None]
    tot = sum(w for _, w in pris)
    return 100 * sum(w for ok, w in pris if ok) / tot if tot else 0.0


def tableau_score(crit):
    """Tableau détaillé du calcul du score (poids, points, explication)."""
    pris_tot = sum(c["poids"] for c in crit if c["ok"] is not None)
    rows = []
    for c in crit:
        etat = "Non évaluable" if c["ok"] is None else ("Satisfait" if c["ok"] else "Non satisfait")
        pts = c["poids"] if c["ok"] else 0
        rows.append({"Critère": c["libelle"], "Règle": c["regle"], "Valeur mesurée": c["valeur"], "Seuil": c["seuil"],
                     "Résultat": etat, "Poids": c["poids"], "Points": pts if c["ok"] is not None else "-",
                     "Pourquoi ce critère": c["pourquoi"]})
    gagne = sum(c["poids"] for c in crit if c["ok"])
    formule = f"Score = {gagne} points obtenus / {pris_tot} points évaluables = {fmt(100 * gagne / pris_tot if pris_tot else 0, 1)} %"
    return pd.DataFrame(rows), formule


def afficher():
    from modules import etats_synthese
    e = etats_synthese.courant()
    st.title("Diagnostic")
    if e is None:
        st.info("Chargez d'abord des états de synthèse dans l'onglet Documents.")
        return
    m = metriques(e["N"], e["N1"], e["info"])
    s = dict(SEUILS_DEFAUT)
    with st.expander("Seuils utilisés pour les critères (modifiables en mode expert)"):
        if st.session_state.get("expert", False):
            for k in s:
                s[k] = st.number_input(k, value=float(s[k]), key="seuil_" + k)
        else:
            st.dataframe(pd.DataFrame([dict(Seuil=k, Valeur=v) for k, v in s.items()]))
    crit = criteres(m, s)
    scores = {op: score(crit[op]) for op in NOMS}
    st.markdown("### Score de chaque opération")
    st.dataframe(pd.DataFrame([dict(Opération=NOMS[o], Score=f"{fmt(scores[o], 0)} %") for o in NOMS]))
    st.caption("Score = points obtenus / points évaluables. Un critère « non évaluable » (donnée absente) est écarté du calcul.")
    for o in NOMS:
        with st.expander(f"Détail du score : {NOMS[o]} ({fmt(scores[o], 0)} %)"):
            t, f = tableau_score(crit[o])
            st.dataframe(t)
            st.markdown(f"**{f}**")
