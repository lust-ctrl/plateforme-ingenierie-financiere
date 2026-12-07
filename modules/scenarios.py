import pandas as pd
import streamlit as st
from documents.avis import afficher_avis
from documents.generateur import (communique_obligataire, note_obligataire, communique_augmentation,
                                  note_augmentation, communique_ipo, note_ipo, communique_fa, note_fa)
from modules import etats_synthese, moteur, reglementation

DOCS = {
    "emprunt": (communique_obligataire, note_obligataire, "emprunt_obligataire"),
    "augmentation": (communique_augmentation, note_augmentation, "augmentation_capital"),
    "ipo": (communique_ipo, note_ipo, "ipo"),
    "fa": (communique_fa, note_fa, "fusion_acquisition"),
}
MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _message(verdict, texte):
    (st.success if verdict == "Favorable" else st.warning if verdict == "Favorable sous conditions" else st.error)(texte)


def afficher():
    st.title("Recommandation automatique")
    etats = etats_synthese.courant()
    if etats is None:
        st.info("Chargez d'abord l'état de synthèse dans la section « États de synthèse ».")
        return
    st.write("La plateforme construit seule les scénarios réalisables à partir de l'état de synthèse, "
             "les évalue, retient le plus favorable pour chaque opération, puis recommande l'opération la plus adaptée. "
             "Chaque opération réalisable dispose de son propre onglet de détail et de ses documents.")

    fichier = st.file_uploader("Société cible (facultatif, pour évaluer une fusion-acquisition)", type=["xlsx"], key="sc_cible")
    cible = None
    if fichier is not None:
        try:
            Nc, _, infoc = etats_synthese.lire(fichier)
            _, manquants = etats_synthese.controler(Nc, infoc)
            if manquants:
                st.error("Rubriques obligatoires non renseignées pour la cible : " + ", ".join(manquants))
            else:
                cible = (Nc, infoc)
        except Exception as err:
            st.error(f"Lecture impossible : {err}")

    r = moteur.analyser(etats["N"], etats["N1"], etats["info"], cible)
    H, src = r["H"], r["src"]
    with st.expander("Hypothèses de marché utilisées"):
        lignes = [
            ("PER sectoriel", moteur.fmt(H["per_s"]), src["per_s"]),
            ("VE/EBE sectoriel", moteur.fmt(H["mult_s"]), src["mult_s"]),
            ("Taux d'impôt", moteur.fmt(H["impot"] * 100, 0) + " %", src["impot"]),
            ("Taux de marché", "coût moyen de la dette" if H["taux_marche"] is None else moteur.fmt(H["taux_marche"] * 100) + " %", src["taux_marche"]),
            ("Frais d'émission obligataire", "0,30 %", "hypothèse par défaut"),
            ("Frais d'introduction en bourse", "3,00 %", "hypothèse par défaut"),
            ("Frais de transaction (acquisition)", "2,00 %", "hypothèse par défaut"),
            ("Décote minimale d'émission", "10 %", "hypothèse par défaut"),
            ("Valeur nominale des obligations", "100 000 MAD", "hypothèse par défaut"),
        ]
        st.dataframe(pd.DataFrame(lignes, columns=["Hypothèse", "Valeur", "Origine"]), hide_index=True, use_container_width=True)
        st.caption("Ces données de marché ne figurent pas dans un état de synthèse. Pour les remplacer, renseignez-les dans la "
                   "feuille Informations du fichier Excel (PER sectoriel, VE/EBE sectoriel, Taux de marché (%), Taux d'impôt (%)).")

    op = r["reco"]
    if op is None:
        st.error("Aucun scénario réalisable avec cet état de synthèse.")
        for o, txt in r["raisons"].items():
            st.write(f"{moteur.NOMS[o]} : {txt}")
        return

    best = r["scenarios"][op][0]
    _message(best["avis"]["verdict"],
             f"Opération recommandée : {moteur.NOMS[op]}. Configuration retenue : {best['params']}. Avis : {best['avis']['verdict']}.")

    viables = [o for o in moteur.NOMS if r["scenarios"][o]]
    viables.sort(key=lambda o: (r["scenarios"][o][0]["rang"], r["diag"][o], r["scenarios"][o][0]["score"]), reverse=True)
    ordre = viables + [o for o in moteur.NOMS if o not in viables]

    equivalentes = [moteur.NOMS[o] for o in viables if o != op and r["scenarios"][o][0]["rang"] == best["rang"]]
    if equivalentes:
        st.info("D'autres opérations obtiennent le même avis : " + ", ".join(equivalentes) +
                ". Elles ont chacune leur onglet ci-dessous, avec leurs scénarios, leur avis et leurs documents.")

    st.subheader("Meilleure configuration de chaque opération")
    lignes = []
    for o in ordre:
        scs, etiquette = r["scenarios"][o], moteur.NOMS[o] + (" (recommandée)" if o == op else "")
        if scs:
            b = scs[0]
            lignes.append({"Opération": etiquette, "Avis": b["avis"]["verdict"],
                           "Adéquation au profil": f"{r['diag'][o]:.0f} / 100",
                           "Configuration la plus favorable": b["params"], "Scénarios testés": len(scs)})
        else:
            lignes.append({"Opération": etiquette, "Avis": "Non réalisable", "Adéquation au profil": f"{r['diag'][o]:.0f} / 100",
                           "Configuration la plus favorable": r["raisons"][o], "Scénarios testés": 0})
    st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True)

    # ---------- DÉTAIL PAR OPÉRATION ----------
    st.subheader("Détail par opération")
    onglets = st.tabs([moteur.NOMS[o] + (" (recommandée)" if o == op else "") for o in ordre])
    for onglet, o in zip(onglets, ordre):
        with onglet:
            scs = r["scenarios"][o]
            if not scs:
                st.info(f"Opération non réalisable avec ces états : {r['raisons'][o]}")
                continue

            top = scs[:10]
            st.markdown(f"**{len(scs)} scénarios testés. Les 10 meilleurs :**")
            st.dataframe(pd.DataFrame([
                {"Rang": i + 1, "Configuration": s["params"], "Avis": s["avis"]["verdict"],
                 "Critères satisfaits": f"{len(s['avis']['forces'])} / {len(s['avis']['forces']) + len(s['avis']['vigilances'])}"}
                for i, s in enumerate(top)]), hide_index=True, use_container_width=True)
            st.caption("Classement : avis, puis nombre de critères satisfaits, puis objectif propre à l'opération "
                       "(montant levé, dilution minimale, produit net ou relution).")

            i = st.selectbox("Scénario affiché", range(len(top)), key=f"choix_{o}",
                             format_func=lambda k, scs=scs: f"{k + 1}. {scs[k]['params']} ({scs[k]['avis']['verdict']})")
            b = top[i]
            _message(b["avis"]["verdict"], f"Scénario affiché : {b['params']}. Avis : {b['avis']['verdict']}.")

            afficher_avis(b["avis"])
            reglementation.afficher(o, [(b["rang"] >= 1, "L'avis d'analyse sur ce scénario n'est pas défavorable.")])

            st.subheader("Documents de ce scénario")
            communique, note, slug = DOCS[o]
            b1, b2 = st.columns(2)
            b1.download_button("Communiqué de presse (Word)", communique(b["d"]), key=f"com_{o}",
                               file_name=f"communique_{slug}.docx", mime=MIME)
            b2.download_button("Note d'analyse et de recommandation (Word)", note(b["d"]), key=f"note_{o}",
                               file_name=f"note_{slug}.docx", mime=MIME)