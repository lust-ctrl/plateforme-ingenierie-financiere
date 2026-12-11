"""Recommandation automatique : scénarios, classement expliqué, calculs détaillés, graphiques et documents."""
import hashlib

import pandas as pd
import streamlit as st

from documents import avis as av
from documents import formules, graphiques, rapports
from modules import diagnostic, etats_synthese, lecteur, moteur, reglementation

NOMS = moteur.NOMS
fmt = moteur.fmt


def _analyse(e, cible):
    cle = hashlib.md5(repr((sorted(e["N"].items()), sorted(map(str, e["info"].items())),
                            None if cible is None else sorted(cible["N"].items()))).encode()).hexdigest()
    if st.session_state.get("_cle_analyse") != cle:
        res = moteur.analyser(e["N"], e["N1"], e["info"], cible=None if cible is None else (cible["N"], cible["info"]))
        st.session_state["_analyse"], st.session_state["_cle_analyse"] = res, cle
    return st.session_state["_analyse"]


def _tableau_scenarios(scs, n=10):
    return pd.DataFrame([{"N°": i + 1, "Scénario": s["params"], "Verdict": s["avis"]["verdict"],
                          "Critères satisfaits": f"{s['avis']['n_ok']} / {s['avis']['n_eval']}",
                          "Score": f"{fmt(s['score'] * 100, 0)} %"} for i, s in enumerate(scs[:n])])


def _graphiques(op, s, scs):
    d = s["d"]
    if op == "emprunt":
        c1, c2 = st.columns(2)
        with c1:
            graphiques.echeancier(d["flux"])
        with c2:
            graphiques.courbe(d["chocs_num"], "Choc (pb)", "Prix (% du nominal)", "Prix du titre selon le taux de marché (choc en points de base)")
    elif op == "augmentation":
        c1, c2 = st.columns(2)
        with c1:
            graphiques.barres_groupees(pd.DataFrame({"Indicateur": ["Autonomie (%)"] * 2, "Moment": ["Avant", "Après"], "Valeur": [d["aut_av"] * 100, d["aut_ap"] * 100]}),
                                       "Indicateur", "Valeur", "Moment", "Autonomie financière", fmt_y=".0f")
        with c2:
            graphiques.barres_groupees(pd.DataFrame({"Indicateur": ["BPA (MAD)"] * 2, "Moment": ["Avant", "Après"],
                                                     "Valeur": [d["bpa_av"], d["bpa_av"] * (1 - d["dilution"])]}),
                                       "Indicateur", "Valeur", "Moment", "BPA à résultat constant", fmt_y=".1f")
    elif op == "ipo":
        c1, c2 = st.columns(2)
        with c1:
            v = pd.DataFrame({"Méthode": list(d["vals"].keys()) + ["Valeur retenue"], "Valeur (MAD)": list(d["vals"].values()) + [d["v_ref"]]})
            graphiques.barres(v, "Méthode", "Valeur (MAD)", "Valorisation selon les méthodes")
        with c2:
            graphiques.barres(pd.DataFrame({"Part": ["Actionnaires actuels", "Nouveaux investisseurs"], "Capital (%)": [d["existants"] * 100, (1 - d["existants"]) * 100]}),
                              "Part", "Capital (%)", "Capital après l'introduction", fmt_y=".0f")
    else:
        c1, c2 = st.columns(2)
        with c1:
            graphiques.barres_groupees(pd.DataFrame({"I": ["BPA (MAD)"] * 2, "Moment": ["Avant", "Pro forma"], "Valeur": [d["bpa_av"], d["bpa_pf"]]}),
                                       "I", "Valeur", "Moment", "BPA de l'acquéreur", fmt_y=".1f")
        with c2:
            graphiques.barres(pd.DataFrame({"Poste": ["Prix payé", "Goodwill", "Dette d'acquisition"], "MAD": [d["prix"], d["goodwill"], d["dette_new"]]}),
                              "Poste", "MAD", "Prix et financement")
    top = scs[:10]
    graphiques.barres(pd.DataFrame({"Scénario": [f"S{i + 1}" for i in range(len(top))], "Score (%)": [x["score"] * 100 for x in top]}),
                      "Scénario", "Score (%)", "Score des dix meilleurs scénarios", fmt_y=".0f", h=240)


def _documents(res, op, idx, nom_cle):
    regl = dict(textes=reglementation.TEXTES[op], dossier=reglementation.DOSSIER[op])
    if st.button("Générer les documents (Word et PDF)", key=f"gen_{nom_cle}"):
        with st.spinner("Rédaction des documents..."):
            com, note = rapports.communique(res, op, idx), rapports.note(res, op, idx, regl)
            st.session_state[f"docs_{nom_cle}"] = dict(
                com_docx=rapports.vers_docx(com), com_pdf=rapports.vers_pdf(com),
                note_docx=rapports.vers_docx(note), note_pdf=rapports.vers_pdf(note))
    D = st.session_state.get(f"docs_{nom_cle}")
    if D:
        slug = {"emprunt": "obligataire", "augmentation": "augmentation", "ipo": "ipo", "fa": "fusion_acquisition"}[op]
        c = st.columns(4)
        c[0].download_button("Communiqué (Word)", D["com_docx"], f"communique_{slug}.docx", key=f"a_{nom_cle}")
        c[1].download_button("Communiqué (PDF)", D["com_pdf"], f"communique_{slug}.pdf", key=f"b_{nom_cle}")
        c[2].download_button("Note d'analyse (Word)", D["note_docx"], f"note_analyse_{slug}.docx", key=f"c_{nom_cle}")
        c[3].download_button("Note d'analyse (PDF)", D["note_pdf"], f"note_analyse_{slug}.pdf", key=f"d_{nom_cle}")
        st.caption("Le communiqué reste neutre ; l'avis et la recommandation figurent dans la note d'analyse.")


def afficher():
    st.title("Recommandation")
    e = etats_synthese.courant()
    if e is None:
        st.info("Chargez d'abord le bilan et le CPC de la société (PDF, Word ou Excel) dans l'onglet Documents.")
        return
    with st.expander("Société cible pour une fusion-acquisition (facultatif)"):
        f = st.file_uploader("États de synthèse de la cible (PDF, Word, Excel)", type=list(lecteur.EXTENSIONS), key="cible_up")
        cible = None
        if f is not None:
            try:
                cible = lecteur.lire_etats(f)
                if cible is None:
                    st.warning("Aucun état de synthèse reconnu dans ce document.")
                else:
                    cible["info"]["Dénomination"] = cible["info"].get("Dénomination", f.name)
                    st.success(f"Cible : {cible['info']['Dénomination']}")
            except Exception as ex:
                st.error(f"Lecture impossible : {ex}")
    res = _analyse(e, cible)
    S, H, src = res["S"], res["H"], res["src"]

    with st.expander("Hypothèses de marché utilisées"):
        st.dataframe(pd.DataFrame([dict(Hypothèse=k, Valeur=("-" if v is None else fmt(v * 100, 1) + " %" if k in ("impot", "taux_marche") else fmt(v)),
                                        Origine=src[k]) for k, v in H.items()]))
        st.caption("Ces valeurs viennent du document si elles y figurent, sinon d'hypothèses de marché usuelles. "
                   "Elles sont modifiables via la feuille « Informations » du modèle Excel.")

    if not res["reco"]:
        st.error("Aucun scénario n'est applicable avec les documents chargés.")
    else:
        b = res["scenarios"][res["reco"]][0]
        st.markdown(f"### Opération recommandée : {NOMS[res['reco']]}")
        st.success(f"{moteur.phrase_classement(res)} Scénario type : {b['params']}.")

    st.markdown("### Comment la recommandation est calculée")
    st.write("Les opérations sont classées selon trois critères appliqués dans cet ordre : **(1)** le verdict du meilleur scénario de l'opération "
             "(Favorable, Favorable sous conditions, Réservé) ; **(2)** le score de diagnostic de la société pour cette opération ; "
             "**(3)** le score du scénario (critères satisfaits / critères évalués).")
    st.dataframe(moteur.table_classement(res))
    graphiques.barres_groupees(
        pd.DataFrame([dict(Opération=NOMS[o].split(" (")[0], Indicateur="Diagnostic", Score=res["diag"][o]) for o in NOMS]
                     + [dict(Opération=NOMS[o].split(" (")[0], Indicateur="Meilleur scénario", Score=res["scenarios"][o][0]["score"] * 100)
                        for o in NOMS if res["scenarios"][o]]),
        "Opération", "Score", "Indicateur", "Scores par opération (%)", fmt_y=".0f")
    with st.expander("Détail du calcul du score de diagnostic de chaque opération"):
        for o in NOMS:
            t, f_ = diagnostic.tableau_score(res["crit"][o])
            st.markdown(f"**{NOMS[o]}**")
            st.dataframe(t)
            st.caption(f_)
    for o, r in res["raisons"].items():
        st.caption(f"{NOMS[o]} : non applicable, {r}")

    ordre = sorted(NOMS, key=lambda o: (o not in res["cands"], res["cands"].index(o) if o in res["cands"] else 9))
    tabs = st.tabs([NOMS[o] + ("" if res["scenarios"][o] else " (non applicable)") for o in ordre])
    for tab, o in zip(tabs, ordre):
        with tab:
            scs = res["scenarios"][o]
            if not scs:
                st.info(f"Non applicable : {res['raisons'].get(o, '')}")
                continue
            st.markdown(f"#### {NOMS[o]} : {len(scs)} scénarios évalués")
            st.dataframe(_tableau_scenarios(scs))
            i = st.selectbox("Scénario affiché", range(min(10, len(scs))), format_func=lambda k, scs=scs: f"S{k + 1} : {scs[k]['params']}", key=f"sel_{o}")
            s = scs[i]
            d = s["d"]
            st.markdown("#### Chiffres clés")
            _metriques(o, d)
            st.markdown("#### Graphiques")
            _graphiques(o, s, scs)
            if o != "emprunt":
                st.markdown("#### Tableau avant / après")
                st.dataframe(d["tableau"])
                if o == "augmentation":
                    st.markdown("**Situation d'un actionnaire détenant 1 % du capital**")
                    st.dataframe(d["compare"])
            else:
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown("**Sensibilité au taux de marché**")
                    st.dataframe(d["scen"])
                with c2:
                    with st.expander("Échéancier complet (MAD)"):
                        st.dataframe(d["echeancier"])
            st.markdown("#### Calculs détaillés")
            st.caption("Chaque ligne indique la formule, son application numérique avec les données de la société, le résultat et sa lecture.")
            st.dataframe(formules.calculs(o, d))
            av.afficher_avis(s["avis"])
            reglementation.afficher(o, e["controles"], d)
            st.markdown("#### Documents")
            _documents(res, o, i, f"{o}_{i}")


def _metriques(o, d):
    c = st.columns(4)
    if o == "emprunt":
        c[0].metric("Montant", f"{fmt(d['N'] / 1e6, 0)} M MAD")
        c[1].metric("Taux facial", f"{fmt(d['c'] * 100)} %")
        c[2].metric("Coût effectif", f"{fmt(d['tre'] * 100, 3)} %")
        c[3].metric("Duration", f"{fmt(d['dur'])} ans")
    elif o == "augmentation":
        c[0].metric("Montant levé", f"{fmt(d['montant'] / 1e6, 0)} M MAD")
        c[1].metric("Prix d'émission", f"{fmt(d['Pe'])} MAD")
        c[2].metric("Valeur du DPS", f"{fmt(d['dps'])} MAD")
        c[3].metric("Dilution", f"{fmt(d['dilution'] * 100)} %")
    elif o == "ipo":
        c[0].metric("Prix d'offre", f"{fmt(d['prix'])} MAD")
        c[1].metric("Produit net", f"{fmt(d['net'] / 1e6, 0)} M MAD")
        c[2].metric("Flottant", f"{fmt(d['flottant'] * 100)} %")
        c[3].metric("PER implicite", fmt(d["per_impl"]))
    else:
        c[0].metric("Prix payé", f"{fmt(d['prix'] / 1e6, 0)} M MAD")
        c[1].metric("Relution du BPA", f"{fmt(d['relution'] * 100)} %")
        c[2].metric("Goodwill", f"{fmt(d['goodwill'] / 1e6, 0)} M MAD")
        c[3].metric("Endettement pro forma", f"{fmt(d['end_pf'] * 100, 0)} %")
