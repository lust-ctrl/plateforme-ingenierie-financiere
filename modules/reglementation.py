import streamlit as st

AMMC_CIRCULAIRES = "https://www.ammc.ma/fr/reglementations/circulaires"
AMMC_EMETTEUR_CDM = "https://www.ammc.ma/fr/espace-emetteurs/liste-des-emetteurs/2750"

TEXTES = {
    "augmentation": [
        ("Loi n° 17-95 (sociétés anonymes)", "Augmentation du capital (art. 182) et droit préférentiel de souscription (art. 189). À vérifier dans le texte."),
        ("Loi n° 44-12", "Appel public à l'épargne : prospectus soumis au visa de l'AMMC (art. 5)."),
        ("Circulaire AMMC n° 03/19", "Opérations et informations financières : contenu et publication du prospectus."),
        ("Loi n° 19-14 et règlement de la Bourse de Casablanca", "Cotation des actions nouvelles. À vérifier dans le texte."),
    ],
    "emprunt": [
        ("Loi n° 44-12", "Appel public à l'épargne : prospectus soumis au visa de l'AMMC (art. 5)."),
        ("Loi n° 17-95 (sociétés anonymes)", "Émission d'obligations (art. 294, 298) et masse des obligataires (art. 301, 301 bis, 302)."),
        ("Circulaire AMMC n° 03/19", "Opérations et informations financières : contenu et publication du prospectus."),
        ("Loi n° 103-12 (si l'émetteur est une banque)", "Établissements de crédit et organismes assimilés."),
        ("Circulaire BAM n° 14/G/2013 (si l'émetteur est une banque)", "Fonds propres réglementaires, classement des dettes subordonnées (art. 20)."),
    ],
}

DOSSIER = {
    "augmentation": ["Autorisation de l'assemblée générale extraordinaire",
                     "Note d'opération établie selon la circulaire AMMC 03/19",
                     "Document de référence de l'exercice enregistré par l'AMMC",
                     "Visa de l'AMMC obtenu avant l'ouverture de la souscription",
                     "Publication de l'extrait du prospectus et du communiqué"],
    "emprunt": ["Autorisation de l'assemblée générale ordinaire",
                "Note d'opération établie selon la circulaire AMMC 03/19",
                "Document de référence de l'exercice enregistré par l'AMMC",
                "Visa de l'AMMC obtenu avant l'ouverture de la souscription",
                "Désignation du mandataire de la masse des obligataires",
                "Publication des taux retenus et des résultats de l'opération"],
}
TEXTES["ipo"] = [
    ("Loi n° 44-12", "Appel public à l'épargne : prospectus préliminaire puis définitif soumis au visa de l'AMMC (art. 5)."),
    ("Circulaire AMMC n° 03/19", "Contenu du prospectus, facteurs de risque, informations financières et communication de l'opération."),
    ("Loi n° 17-95 (sociétés anonymes)", "Augmentation de capital et forme de la société. À vérifier dans le texte."),
    ("Loi n° 19-14 et règlement général de la Bourse de Casablanca", "Admission à la cote et conditions de flottant. À vérifier dans le texte."),
]
DOSSIER["ipo"] = [
    "Autorisation de l'assemblée générale extraordinaire (augmentation de capital et cotation)",
    "Prospectus préliminaire établi selon la circulaire AMMC 03/19",
    "Visa de l'AMMC sur le prospectus préliminaire",
    "Fixation du prix et prospectus définitif visé par l'AMMC",
    "Demande d'admission à la Bourse de Casablanca",
    "Publication du prospectus et du communiqué de presse",
]
TEXTES["fa"] = [
    ("Loi n° 104-12 (liberté des prix et de la concurrence)", "Notification préalable des opérations de concentration au Conseil de la concurrence (art. 11 à 13), examen initial de 60 jours (art. 15). Seuils fixés par décret, à vérifier."),
    ("Loi n° 17-95 (sociétés anonymes)", "Dispositions applicables à la fusion et aux augmentations de capital rémunérant des apports. À vérifier dans le texte."),
    ("Loi n° 44-12 et circulaire AMMC n° 03/19", "Si l'opération passe par une émission de titres offerte au public ou une offre publique, le document d'information est soumis au visa de l'AMMC. À vérifier selon la forme de l'opération."),
    ("Loi n° 19-14 et règlement général de la Bourse", "Offre publique sur une cible cotée et franchissements de seuils. À vérifier dans le texte."),
]
DOSSIER["fa"] = [
    "Décision des organes de l'acquéreur et de la cible (conseil, assemblées)",
    "Évaluation et due diligence de la cible",
    "Notification au Conseil de la concurrence avant la réalisation, si les seuils sont atteints",
    "Document d'information visé par l'AMMC, si l'opération le requiert",
    "Réalisation de l'opération et formalités de publicité légale",
]

def afficher(operation, controles):
    """controles : liste de tuples (condition_booléenne, message)."""
    st.subheader("Cadre réglementaire et AMMC")

    with st.expander("Textes applicables", expanded=True):
        for titre, objet in TEXTES[operation]:
            st.markdown(f"**{titre}** : {objet}")
        st.markdown(f"[Circulaires de l'AMMC]({AMMC_CIRCULAIRES}) | "
                    f"[Opérations visées de Crédit du Maroc sur le site de l'AMMC]({AMMC_EMETTEUR_CDM})")

    st.markdown("**Contrôles de conformité automatiques**")
    for ok, message in controles:
        (st.success if ok else st.warning)(("Conforme : " if ok else "À vérifier : ") + message)

    st.markdown("**Dossier à constituer pour le visa de l'AMMC**")
    faits = [st.checkbox(item, key=f"{operation}_{i}") for i, item in enumerate(DOSSIER[operation])]
    st.progress(sum(faits) / len(faits), text=f"{sum(faits)} pièce(s) sur {len(faits)} réunies")
    st.caption("Le visa de l'AMMC porte sur la cohérence de l'information, il ne garantit ni la qualité de l'émetteur ni l'opportunité de l'opération.")