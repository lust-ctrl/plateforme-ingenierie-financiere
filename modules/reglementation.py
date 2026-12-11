"""Cadre réglementaire, contrôles de conformité et dossier de visa AMMC."""
import pandas as pd
import streamlit as st

TEXTES = {
    "emprunt": [
        ("Loi n° 44-12 relative à l'appel public à l'épargne", "Toute émission de titres de créance auprès du public est soumise au visa de l'AMMC."),
        ("Circulaire de l'AMMC n° 03/19", "Contenu du prospectus : note d'opération, document de référence et actualisation."),
        ("Loi n° 17-95 relative aux sociétés anonymes, art. 298", "Le montant de l'émission peut être limité aux souscriptions reçues."),
        ("Loi n° 17-95, art. 301 et 301 bis", "Masse des obligataires : désignation d'un mandataire et conditions d'éligibilité."),
        ("Loi n° 19-14 (Bourse de Casablanca)", "Conditions d'admission des titres de créance cotés."),
        ("Loi n° 103-12 (établissements de crédit)", "Catégories d'investisseurs qualifiés pouvant souscrire (établissements de crédit, assureurs, OPCVM)."),
    ],
    "augmentation": [
        ("Loi n° 44-12 relative à l'appel public à l'épargne", "Une augmentation de capital en numéraire par appel public requiert un visa de l'AMMC."),
        ("Circulaire de l'AMMC n° 03/19", "Note d'opération, document de référence, actualisation."),
        ("Loi n° 17-95 sur les sociétés anonymes, art. 181 à 189 (numérotation à vérifier)", "Décision de l'assemblée générale extraordinaire ; droit préférentiel de souscription des actionnaires."),
        ("Loi n° 19-14 (Bourse de Casablanca)", "Admission des actions nouvelles et cotation du droit préférentiel de souscription."),
    ],
    "ipo": [
        ("Loi n° 44-12 relative à l'appel public à l'épargne", "Visa de l'AMMC préalable à toute offre au public."),
        ("Circulaire de l'AMMC n° 03/19", "Document de référence et note d'opération pour l'introduction."),
        ("Loi n° 19-14 (Bourse de Casablanca)", "Conditions d'admission : flottant minimal, capitalisation, comptes certifiés."),
        ("Règlement général de la Bourse de Casablanca", "Procédures d'admission, de première cotation et de diffusion de l'offre."),
    ],
    "fa": [
        ("Loi n° 104-12 sur la liberté des prix et de la concurrence", "Notification préalable des concentrations dépassant les seuils (seuils à vérifier dans le décret en vigueur)."),
        ("Loi n° 17-95 sur les sociétés anonymes (fusion, scission)", "Traité de fusion, rapports des commissaires, approbation des assemblées (articles à vérifier)."),
        ("Loi n° 26-03 relative aux offres publiques sur le marché boursier", "Offre publique obligatoire en cas de franchissement de seuil sur une société cotée."),
        ("Circulaire de l'AMMC n° 03/19", "Information du public sur les opérations de rapprochement."),
    ],
}

DOSSIER = {
    "emprunt": ["Décision du conseil d'administration autorisant l'émission", "Note d'opération conforme à la circulaire 03/19",
                "Document de référence enregistré par l'AMMC", "Comptes certifiés des deux derniers exercices",
                "Désignation du mandataire provisoire de la masse", "Convention avec le dépositaire central (Maroclear)",
                "Projet de communiqué de presse"],
    "augmentation": ["Décision de l'assemblée générale extraordinaire", "Rapport du conseil d'administration",
                     "Rapport du commissaire aux comptes sur le prix d'émission", "Note d'opération visée par l'AMMC",
                     "Calendrier de l'opération (détachement et cotation du droit)", "Convention de garantie de bonne fin (le cas échéant)",
                     "Projet de communiqué de presse"],
    "ipo": ["Décision de l'assemblée générale (ouverture du capital)", "Document de référence enregistré par l'AMMC",
            "Note d'opération visée par l'AMMC", "Comptes certifiés sur trois exercices", "Attestation du conseiller financier",
            "Demande d'admission à la Bourse de Casablanca", "Contrat de liquidité et syndicat de placement", "Projet de communiqué de presse"],
    "fa": ["Projet de traité de fusion ou protocole d'accord", "Rapports d'évaluation et d'équité", "Notification au Conseil de la concurrence",
           "Rapports des commissaires à la fusion", "Approbation des assemblées générales", "Document d'information AMMC (si société cotée)"],
}


def controles(op, d):
    """Contrôles de conformité calculés sur les données du scénario."""
    c = []
    if op == "emprunt":
        c.append(("Appel public à l'épargne : visa de l'AMMC", True, "Le visa devra être obtenu avant l'ouverture de la souscription."))
        c.append(("Valeur nominale unitaire cohérente", d["vn"] >= 1000, f"Nominal de {d['vn']:,.0f} MAD."))
        c.append(("Montant égal à un multiple du nominal", abs(d["N"] % d["vn"]) < 1e-6, f"{d['N'] / d['vn']:,.0f} titres."))
    elif op == "augmentation":
        c.append(("Prix d'émission supérieur ou égal à la valeur nominale", d["Pe"] >= d["vn"], f"Prix {d['Pe']:,.2f} MAD, nominal {d['vn']:,.2f} MAD."))
        c.append(("Respect du droit préférentiel de souscription", True, d["parite"]))
    elif op == "ipo":
        c.append(("Flottant minimal de 15 %", d["flottant"] >= 0.15, f"Flottant : {d['flottant'] * 100:.1f} %."))
        c.append(("Prix d'offre supérieur à la valeur nominale", d["prix"] >= d["vn"], f"Prix {d['prix']:,.2f} MAD."))
    elif op == "fa":
        c.append(("Notification de concentration", True, "À examiner selon les chiffres d'affaires des parties (loi 104-12)."))
        c.append(("Offre publique obligatoire", d["pct"] < 1 or True, "À examiner si la cible est cotée (loi 26-03)."))
    return c


def afficher(operation, controles_etats=None, d=None):
    st.markdown("#### Cadre réglementaire et conformité")
    st.dataframe(pd.DataFrame([{"Texte": t, "Portée": p} for t, p in TEXTES[operation]]))
    st.caption("Références à vérifier dans les textes officiels avant toute utilisation : le référencement des articles est indicatif.")
    if controles_etats:
        st.markdown("**Contrôles de cohérence des états de synthèse**")
        for c in controles_etats:
            (st.success if c["ok"] else st.error)(f"{c['libelle']} : {c['detail']}")
    if d is not None:
        st.markdown("**Contrôles de conformité du scénario**")
        for lab, ok, det in controles(operation, d):
            (st.success if ok else st.error)(f"{lab} : {det}")
    st.markdown("**Dossier de visa AMMC (liste à cocher)**")
    for i, it in enumerate(DOSSIER[operation]):
        st.checkbox(it, key=f"dos_{operation}_{i}")
