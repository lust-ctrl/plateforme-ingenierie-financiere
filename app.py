import pandas as pd
import streamlit as st

st.set_page_config(page_title="Ingénierie financière", layout="wide", initial_sidebar_state="collapsed")

import theme
from modules import (augmentation_capital, ipo, fusion_acquisition, emprunt_obligataire,
                     etats_synthese, diagnostic, scenarios)


def _tableau(data, *args, **kwargs):
    """Remplace st.dataframe par un tableau HTML, qui suit le mode sombre ou clair."""
    df = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    html = df.to_html(index=False, border=0, escape=True, classes="tab").replace("\n", "")
    st.markdown(f'<div class="tabwrap">{html}</div>', unsafe_allow_html=True)


st.dataframe = _tableau

mode = "sombre" if st.session_state.get("sombre", True) else "clair"
st.markdown(theme.css(mode), unsafe_allow_html=True)


def accueil():
    etats = etats_synthese.courant()
    st.markdown("".join([
        '<div class="intro"><div class="kicker">ENCG OUJDA | DENCG FINANCE</div>',
        '<div class="titre-hero">Plateforme d\'ingénierie financière</div>',
        "<p>Chargez un état de synthèse : la plateforme construit les scénarios, recommande l'opération la plus favorable, "
        "contrôle sa conformité réglementaire et rédige les documents.</p>",
        '<div class="filet"></div></div>',
    ]), unsafe_allow_html=True)
    if etats is not None:
        st.markdown(f'<div class="puce">Société chargée : {etats["info"]["Dénomination"]}</div>', unsafe_allow_html=True)

    st.markdown("".join([
        '<div class="etapes">',
        '<div class="etape"><div class="num">1</div><b>Charger l\'état de synthèse</b><span>Bilan et CPC au format du modèle Excel.</span></div>',
        '<div class="etape"><div class="num">2</div><b>Lancer la recommandation</b><span>Des dizaines de scénarios évalués automatiquement.</span></div>',
        '<div class="etape"><div class="num">3</div><b>Télécharger les documents</b><span>Communiqué et note d\'analyse avec avis et recommandation.</span></div>',
        "</div>",
    ]), unsafe_allow_html=True)

    st.markdown("### Opérations couvertes")
    cartes = [
        ("01", "Emprunt obligataire", "Montant selon la capacité d'endettement, échéancier, rendement, coût effectif, duration et scénarios de taux."),
        ("02", "Augmentation de capital", "Montant selon l'autonomie financière, parité, valeur du droit préférentiel, dilution."),
        ("03", "Introduction en bourse", "Valorisation par multiples, prix d'offre, structure de l'offre, flottant et produit net."),
        ("04", "Fusion-acquisition", "Valorisation de la cible, financement, parité d'échange, relution du BPA et situation pro forma."),
    ]
    html = ['<div class="grille">']
    for idx, titre, texte in cartes:
        html.append(f'<div class="carte"><div class="idx">{idx}</div><h4>{titre}</h4><p>{texte}</p>'
                    f'<div class="statut">DISPONIBLE</div></div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)
    st.write("")
    st.caption("Chaque opération est rattachée au cadre réglementaire (AMMC, lois 44-12, 17-95, 104-12) "
               "avec des contrôles de conformité et un dossier de visa.")


NAV = {"Accueil": accueil, "États de synthèse": etats_synthese.afficher,
       "Recommandation": scenarios.afficher, "Diagnostic": diagnostic.afficher}
if st.session_state.get("expert", False):
    NAV.update({"Emprunt": emprunt_obligataire.afficher, "Augmentation": augmentation_capital.afficher,
                "IPO": ipo.afficher, "Fusion-acquisition": fusion_acquisition.afficher})
if st.session_state.get("nav") not in NAV:
    st.session_state["nav"] = "Accueil"

st.markdown('<div class="marq"></div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns([2, 6, 2.2])
c1.markdown('<div class="brand">Ingénierie financière<small>ENCG OUJDA | DENCG</small></div>', unsafe_allow_html=True)
choix = c2.radio("Navigation", list(NAV.keys()), horizontal=True, label_visibility="collapsed", key="nav")
c3.toggle("Sombre", value=True, key="sombre")
c3.toggle("Expert", value=False, key="expert")

NAV[choix]()