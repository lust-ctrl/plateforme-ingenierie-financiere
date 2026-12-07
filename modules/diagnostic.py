import pandas as pd
import streamlit as st

SEUILS_DEFAUT = {
    "aut_min": 30.0, "aut_haut": 40.0, "endet_max": 100.0, "endet_haut": 150.0,
    "couv_min": 3.0, "couv_bas": 2.5, "couv_acq": 4.0, "lev_max": 3.5, "lev_acq": 2.5, "roe_min": 10.0,
}


def _v(d, k):
    x = d.get(k)
    return None if x is None or pd.isna(x) else float(x)


def metriques(N, N1, info):
    cp, tp, dettes, rn = (_v(N, k) for k in ("cp", "total_passif", "dettes_fin", "rn"))
    rex, chf, dot, rn1 = _v(N, "rex"), _v(N, "ch_fin"), _v(N, "dotations"), _v(N1, "rn")
    ebitda = rex + dot if rex is not None and dot is not None else None
    cote = str(info.get("Société cotée (Oui/Non)", "")).strip().lower()
    return {
        "aut": cp / tp, "endet": dettes / cp, "roe": rn / cp, "rn": rn, "cp": cp, "tp": tp, "dettes": dettes,
        "couv": rex / chf if rex is not None and chf else None,
        "lev": dettes / ebitda if ebitda and ebitda > 0 else None,
        "croiss": (rn - rn1) / abs(rn1) if rn1 else None,
        "cote": True if cote.startswith("o") else False if cote.startswith("n") else None,
    }


def _inf(a, b):
    return None if a is None else a < b


def _sup(a, b):
    return None if a is None else a >= b


def criteres(m, s):
    aut, end, roe = m["aut"] * 100, m["endet"] * 100, m["roe"] * 100
    return {
        "Emprunt obligataire": [
            (f"Autonomie financière ≥ {s['aut_min']:.0f} % ({aut:.1f} %)", aut >= s["aut_min"], 2),
            (f"Dettes de financement / capitaux propres ≤ {s['endet_max']:.0f} % ({end:.0f} %)", end <= s["endet_max"], 2),
            ("Couverture des charges financières ≥ " + f"{s['couv_min']:.1f}", _sup(m["couv"], s["couv_min"]), 2),
            (f"Dettes / EBE ≤ {s['lev_max']:.1f}", None if m["lev"] is None else m["lev"] <= s["lev_max"], 1),
            ("Résultat net positif", m["rn"] > 0, 1),
        ],
        "Augmentation de capital": [
            (f"Autonomie financière < {s['aut_min']:.0f} % ({aut:.1f} %)", aut < s["aut_min"], 2),
            (f"Dettes / capitaux propres > {s['endet_haut']:.0f} % ({end:.0f} %)", end > s["endet_haut"], 2),
            (f"Couverture des charges financières < {s['couv_bas']:.1f}", _inf(m["couv"], s["couv_bas"]), 1),
            ("Société cotée (droit préférentiel négociable)", m["cote"], 1),
            ("Résultat net positif", m["rn"] > 0, 1),
        ],
        "Introduction en bourse": [
            ("Société non cotée", None if m["cote"] is None else not m["cote"], 3),
            ("Résultat net positif", m["rn"] > 0, 2),
            ("Résultat net en croissance", None if m["croiss"] is None else m["croiss"] > 0, 1),
            (f"Rentabilité des capitaux propres ≥ {s['roe_min']:.0f} % ({roe:.1f} %)", roe >= s["roe_min"], 1),
            (f"Autonomie financière ≥ {s['aut_min']:.0f} %", aut >= s["aut_min"], 1),
        ],
        "Fusion-acquisition (acquéreur)": [
            (f"Autonomie financière ≥ {s['aut_haut']:.0f} %", aut >= s["aut_haut"], 2),
            ("Couverture des charges financières ≥ " + f"{s['couv_acq']:.1f}", _sup(m["couv"], s["couv_acq"]), 2),
            (f"Dettes / EBE ≤ {s['lev_acq']:.1f}", None if m["lev"] is None else m["lev"] <= s["lev_acq"], 1),
            ("Résultat net positif", m["rn"] > 0, 1),
            (f"Rentabilité des capitaux propres ≥ {s['roe_min']:.0f} %", roe >= s["roe_min"], 1),
        ],
    }


def score(crit):
    pris = [(ok, w) for _, ok, w in crit if ok is not None]
    tot = sum(w for _, w in pris)
    return 100 * sum(w for ok, w in pris if ok) / tot if tot else 0.0


def verdict(nom, sc, m):
    if nom == "Introduction en bourse" and m["cote"]:
        return "Non applicable (déjà cotée)"
    if nom.startswith("Fusion"):
        return "Conditionnelle : dépend d'une cible" if sc >= 70 else "Peu adaptée"
    return "Recommandée" if sc >= 70 else "Possible" if sc >= 40 else "Peu adaptée"


def afficher():
    from modules import etats_synthese
    st.title("Diagnostic : quelle opération choisir ?")
    etats = etats_synthese.courant()
    if etats is None:
        st.info("Chargez d'abord l'état de synthèse dans la section « États de synthèse ».")
        return
    m = metriques(etats["N"], etats["N1"], etats["info"])
    with st.expander("Seuils d'analyse (paramètres méthodologiques modifiables)"):
        s, cols = {}, st.columns(5)
        noms = {"aut_min": "Autonomie min. (%)", "aut_haut": "Autonomie élevée (%)", "endet_max": "Endettement max (%)",
                "endet_haut": "Endettement élevé (%)", "couv_min": "Couverture min.", "couv_bas": "Couverture faible",
                "couv_acq": "Couverture acquéreur", "lev_max": "Dettes/EBE max", "lev_acq": "Dettes/EBE acquéreur",
                "roe_min": "ROE min. (%)"}
        for i, (k, v) in enumerate(SEUILS_DEFAUT.items()):
            s[k] = cols[i % 5].number_input(noms[k], value=v, key="seuil_" + k)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Autonomie financière", f"{m['aut'] * 100:.1f} %")
    c2.metric("Dettes / capitaux propres", f"{m['endet'] * 100:.0f} %")
    c3.metric("Couverture des intérêts", "n.d." if m["couv"] is None else f"{m['couv']:.2f} x")
    c4.metric("Rentabilité (ROE)", f"{m['roe'] * 100:.1f} %")
    if m["cote"] is None:
        st.warning("Le fichier ne précise pas si la société est cotée : l'introduction en bourse n'est pas évaluée.")

    crit = criteres(m, s)
    lignes = []
    for nom, c in crit.items():
        sc = score(c)
        av = verdict(nom, sc, m)
        if av.startswith("Non applicable"):
            sc = 0
        lignes.append({"Opération": nom, "Score": round(sc), "Avis": av})
    df = pd.DataFrame(lignes).sort_values("Score", ascending=False, kind="stable")
    candidats = df[~df["Opération"].str.startswith("Fusion") & ~df["Avis"].str.startswith("Non applicable")]
    if m["cote"] is None:
        candidats = candidats[candidats["Opération"] != "Introduction en bourse"]
    meilleur = candidats.iloc[0]
    if meilleur["Score"] >= 40:
        st.success(f"Opération la plus pertinente : **{meilleur['Opération']}** (score {meilleur['Score']}/100). "
                   f"Ouvrez la section correspondante pour la calculer.")
    else:
        st.warning("Aucune opération ne ressort clairement : situation à analyser plus finement.")
    st.dataframe(df, hide_index=True, use_container_width=True)

    for nom, c in crit.items():
        with st.expander(f"Détail : {nom}"):
            for texte, ok, w in c:
                st.markdown(
                    ("**Satisfait** : " if ok else "**Non satisfait** : " if ok is False else "**Non évalué** : ")
                    + texte + f" (poids {w})")
    st.subheader("Repères chiffrés")
    capacite = max(0.0, s["endet_max"] / 100 * m["cp"] - m["dettes"])
    st.write(f"Capacité d'endettement supplémentaire (jusqu'à {s['endet_max']:.0f} % des capitaux propres) : "
             f"{capacite:,.0f} MAD".replace(",", " "))
    t = s["aut_min"] / 100
    if m["aut"] < t:
        besoin = (t * m["tp"] - m["cp"]) / (1 - t)
        st.write(f"Fonds propres à lever pour atteindre {s['aut_min']:.0f} % d'autonomie : {besoin:,.0f} MAD".replace(",", " "))
    st.caption("Les scores et les seuils sont des conventions d'analyse pédagogiques, pas des règles légales. "
               "Une fusion-acquisition dépend d'une cible et d'un projet stratégique : le fichier seul ne suffit pas.")