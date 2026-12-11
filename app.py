import pandas as pd
import streamlit as st

st.set_page_config(page_title="Valora | Ingénierie financière", layout="wide", initial_sidebar_state="collapsed")

import theme
from modules import diagnostic, etats_synthese, operation_existante, scenarios

NOM = "Valora"
SLOGAN = "Du bilan à l'opération : la décision financière, démontrée."


def _tableau(data, *args, **kwargs):
    """Remplace st.dataframe par un tableau HTML, qui suit le mode sombre ou clair."""
    df = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    html = df.to_html(index=False, border=0, escape=True, classes="tab").replace("\n", "")
    st.markdown(f'<div class="tabwrap">{html}</div>', unsafe_allow_html=True)


st.dataframe = _tableau

mode = "sombre" if st.session_state.get("sombre", True) else "clair"
st.markdown(theme.css(mode), unsafe_allow_html=True)
st.markdown("""<style>
.intro .slogan { font-family:'Cormorant Garamond',Georgia,serif; font-style:italic; font-size:clamp(1.3rem,2.4vw,2rem);
    color:var(--acc2); margin:6px 0 18px 0; letter-spacing:.01em; }
.intro p { max-width:760px; margin-left:auto; margin-right:auto; }
</style>""", unsafe_allow_html=True)


def accueil():
    etats = etats_synthese.courant()
    op = etats_synthese.operation_courante()
    st.markdown("".join([
        '<div class="intro"><div class="kicker">ENCG OUJDA | DENCG FINANCE</div>',
        f'<div class="titre-hero">{NOM}</div>',
        f'<div class="slogan">{SLOGAN}</div>',
        "<p>Déposez un bilan et un CPC, ou une note d'opération déjà rédigée, en PDF, Word ou Excel. Valora lit le document, "
        "construit les scénarios, recommande l'opération la plus favorable en montrant chaque calcul et chaque score, "
        "contrôle la conformité réglementaire et rédige les documents en Word et en PDF.</p>",
        '<div class="filet"></div></div>',
    ]), unsafe_allow_html=True)
    puces = []
    if etats is not None:
        puces.append(f'<span class="puce">Société chargée : {etats["info"]["Dénomination"]}</span>')
    if op is not None:
        puces.append(f'<span class="puce">Opération chargée : {op.get("emetteur") or op["source"]}</span>')
    if puces:
        st.markdown("&nbsp;&nbsp;".join(puces), unsafe_allow_html=True)

    st.markdown("".join([
        '<div class="etapes">',
        '<div class="etape"><div class="num">1</div><b>Déposer les documents</b><span>PDF, Word ou Excel : bilan, CPC, note d\'opération.</span></div>',
        '<div class="etape"><div class="num">2</div><b>Lire la recommandation</b><span>Scénarios, classement et scores expliqués ligne par ligne.</span></div>',
        '<div class="etape"><div class="num">3</div><b>Télécharger les documents</b><span>Communiqué et note d\'analyse en Word et en PDF.</span></div>',
        "</div>",
    ]), unsafe_allow_html=True)

    st.markdown("### Ce que fait Valora")
    cartes = [
        ("01", "Lecture universelle", "PDF, Word ou Excel : les états de synthèse et les caractéristiques d'une opération sont retrouvés et affichés avec leur source."),
        ("02", "Recommandation expliquée", "Emprunt, augmentation de capital, introduction en bourse, fusion-acquisition : classement et score détaillés critère par critère."),
        ("03", "Étude d'une opération existante", "Une note d'opération est analysée, comparée à des scénarios alternatifs et résumée dans une synthèse."),
        ("04", "Calculs visibles", "Formules, applications numériques, tableaux et graphiques pour chaque scénario sélectionné."),
        ("05", "Conformité", "Textes applicables, contrôles de cohérence et dossier de visa AMMC à cocher."),
        ("06", "Documents élégants", "Communiqué neutre et note d'analyse avec avis et recommandation, en Word et en PDF."),
    ]
    html = ['<div class="grille">']
    for idx, titre, texte in cartes:
        html.append(f'<div class="carte"><div class="idx">{idx}</div><h4>{titre}</h4><p>{texte}</p></div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)
    st.write("")
    st.caption("Chaque opération est rattachée au cadre réglementaire (AMMC, lois 44-12, 17-95, 104-12).")


NAV = {"Accueil": accueil, "Documents": etats_synthese.afficher, "Recommandation": scenarios.afficher,
       "Opération existante": operation_existante.afficher, "Diagnostic": diagnostic.afficher}
if st.session_state.get("nav") not in NAV:
    st.session_state["nav"] = "Accueil"

st.markdown('<div class="marq"></div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns([2, 7, 2.2])
c1.markdown(f'<div class="brand">{NOM}<small>INGÉNIERIE FINANCIÈRE</small></div>', unsafe_allow_html=True)
choix = c2.radio("Navigation", list(NAV.keys()), horizontal=True, label_visibility="collapsed", key="nav")
c3.toggle("Sombre", value=True, key="sombre")
c3.toggle("Expert", value=False, key="expert")

NAV[choix]()
