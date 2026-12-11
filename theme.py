import base64
from io import BytesIO
from pathlib import Path
from string import Template
import streamlit as st
from PIL import Image

DOSSIER = Path(__file__).parent / "assets"
EXTENSIONS = ("jpg", "jpeg", "png", "webp")
VOILE_SOMBRE = "linear-gradient(180deg, rgba(5,7,11,0.86) 0%, rgba(7,10,16,0.78) 50%, rgba(5,7,11,0.92) 100%)"
VOILE_CLAIR = "linear-gradient(180deg, rgba(244,240,232,0.66) 0%, rgba(244,240,232,0.58) 50%, rgba(244,240,232,0.74) 100%)"

PALETTES = {
    "sombre": dict(
        bg="#07090D", barre="rgba(7,10,16,0.80)", surface="rgba(14,20,30,0.72)", surface2="rgba(20,28,42,0.96)",
        champ="rgba(255,255,255,0.07)", texte="#EEEAE2", muet="#A3ACB8", trait="rgba(216,200,166,0.20)",
        accent="#6C9BE6", accent2="#D8C8A6", bouton="#2F63B8", ombre="0 10px 30px rgba(0,0,0,0.45)",
        survol="rgba(108,155,230,0.16)", op_sombre="1", op_clair="0",
        graphique="none"),
    "clair": dict(
        bg="#F4F0E8", barre="rgba(244,240,232,0.86)", surface="rgba(255,255,255,0.78)", surface2="rgba(255,255,255,0.98)",
        champ="rgba(16,24,38,0.05)", texte="#101826", muet="#586271", trait="rgba(16,24,38,0.15)",
        accent="#1F4F94", accent2="#A08A5E", bouton="#1F4F94", ombre="0 10px 30px rgba(16,24,38,0.12)",
        survol="rgba(31,79,148,0.10)", op_sombre="0", op_clair="1",
        graphique="none"),
}

CSS = Template("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Jost:wght@300;400;500;600&display=swap');
:root { --img-sombre:url("$image_sombre"); --img-clair:url("$image_clair"); --tr:background-color .8s ease, color .8s ease, border-color .8s ease, box-shadow .8s ease;
        --bg:$bg; --barre:$barre; --surf:$surface; --surf2:$surface2; --champ:$champ; --txt:$texte;
        --mut:$muet; --trait:$trait; --acc:$accent; --acc2:$accent2; --btn:$bouton; --ombre:$ombre; --survol:$survol; }
html, body, .stApp { font-family:'Jost',sans-serif; color:var(--txt); }
.stApp { background-color:var(--bg); }
.stApp::before, .stApp::after { content:""; position:fixed; inset:0; background-size:cover, cover; background-position:center, center 30%;
    filter:blur(2px) saturate(0.95); transform:scale(1.04); z-index:0; pointer-events:none; transition:opacity 1.2s ease; }
.stApp::before { background-image:$voile_sombre, var(--img-sombre); opacity:$op_sombre; }
.stApp::after { background-image:$voile_clair, var(--img-clair); opacity:$op_clair; }
.stApp *, .stApp *::before, .stApp *::after { transition:var(--tr); }
[data-testid="stAppViewContainer"], [data-testid="stMain"], .stMain { background:transparent !important; position:relative; z-index:1; }
header[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stToolbar"], #MainMenu, footer { display:none !important; }
.block-container { max-width:1280px; padding:7rem 2rem 4rem 2rem; }
@keyframes apparition { from { opacity:0; transform:translateY(18px); } to { opacity:1; transform:none; } }
[data-testid="stElementContainer"], .element-container { animation:apparition .6s ease both; }

/* Titres */
h1, h2, h3, h4 { font-family:'Cormorant Garamond',Georgia,serif !important; color:var(--txt) !important; letter-spacing:-0.01em; }
h1 { font-size:3.9rem !important; font-weight:600 !important; line-height:1.02 !important; padding:1.2rem 0 0.2rem 0 !important; }
h1::after { content:""; display:block; width:90px; height:3px; margin-top:18px; border-radius:2px;
    background:linear-gradient(90deg,var(--acc),var(--acc2)); transition:width .5s ease; }
h1:hover::after { width:200px; }
h2 { font-size:2.3rem !important; font-weight:600 !important; }
h3 { font-size:2.1rem !important; font-weight:600 !important; margin-top:2.2rem !important; padding-bottom:10px !important;
     border-bottom:1px solid var(--trait); }
.stMarkdown, .stMarkdown p, .stMarkdown li, [data-testid="stWidgetLabel"] p, label p { color:var(--txt); }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color:var(--mut) !important; }

/* Barre de navigation pleine largeur, collée en haut */
:is(.element-container, [data-testid="stElementContainer"]):has(.marq) { height:0 !important; margin:0 !important;
    padding:0 !important; overflow:hidden; animation:none !important; }
:is(.element-container, [data-testid="stElementContainer"]):has(.marq) + div {
    position:fixed; top:0; left:0; right:0; width:100%; z-index:999; margin:0; align-items:center;
    background:var(--barre); backdrop-filter:blur(20px) saturate(1.3); -webkit-backdrop-filter:blur(20px) saturate(1.3);
    border-bottom:1px solid var(--trait); padding:.7rem 2.8rem; box-shadow:0 10px 34px rgba(0,0,0,.22); }
.marq { height:0; margin:0; }
.brand { font-family:'Cormorant Garamond',Georgia,serif; font-size:1.65rem; font-weight:600; line-height:1.05; color:var(--txt); letter-spacing:.01em; }
.brand small { display:block; font:500 .58rem 'Jost',sans-serif; letter-spacing:.3em; color:var(--acc2); margin-top:5px; }
[data-testid="stRadio"] [role="radiogroup"] { flex-direction:row; flex-wrap:wrap; gap:2px; justify-content:center; }
[data-testid="stRadio"] label { position:relative; padding:12px 18px; border-radius:2px; cursor:pointer;
    transition:background .3s ease, transform .3s ease; }
[data-testid="stRadio"] label > div:first-child { display:none; }
[data-testid="stRadio"] label p { font-size:.76rem; font-weight:500; letter-spacing:.17em; text-transform:uppercase; color:var(--mut); transition:color .3s ease; }
[data-testid="stRadio"] label::after { content:""; position:absolute; left:18px; right:18px; bottom:5px; height:1px;
    background:var(--acc2); transform:scaleX(0); transform-origin:center; transition:transform .35s ease; }
[data-testid="stRadio"] label:hover { transform:translateY(-2px); }
[data-testid="stRadio"] label:hover p { color:var(--txt); }
[data-testid="stRadio"] label:hover::after { transform:scaleX(1); }
[data-testid="stRadio"] label:has(input:checked) p { color:var(--txt); font-weight:600; }
[data-testid="stRadio"] label:has(input:checked)::after { transform:scaleX(1); height:2px; background:var(--acc); }
:is(.element-container, [data-testid="stElementContainer"]):has(.marq) + div :is([data-testid="stColumn"], [data-testid="column"]):last-child [data-testid="stVerticalBlock"] {
    flex-direction:row !important; justify-content:flex-end; align-items:center; gap:2rem; }
:is(.element-container, [data-testid="stElementContainer"]):has(.marq) + div :is([data-testid="stColumn"], [data-testid="column"]):last-child [data-testid="stElementContainer"] {
    width:auto !important; flex:0 0 auto; animation:none; }
[data-testid="stToggle"] label { cursor:pointer; gap:.6rem; }
[data-testid="stToggle"] p { font-size:.66rem !important; letter-spacing:.2em; text-transform:uppercase; font-weight:500; color:var(--mut) !important; transition:color .3s ease; }
[data-testid="stToggle"] label:hover p { color:var(--txt) !important; }

/* Indicateurs */
[data-testid="stMetric"] { background:var(--surf); backdrop-filter:blur(12px); border:1px solid var(--trait);
    border-left:3px solid var(--acc); border-radius:12px; padding:18px 20px; box-shadow:var(--ombre);
    transition:transform .3s ease, box-shadow .8s ease, border-color .8s ease, background-color .8s ease; }
[data-testid="stMetric"]:hover { transform:translateY(-5px); border-left-color:var(--acc2); box-shadow:0 18px 40px rgba(0,0,0,.30); }
[data-testid="stMetricLabel"] p { text-transform:uppercase; letter-spacing:.12em; font-size:.68rem; color:var(--mut) !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div { font-family:'Cormorant Garamond',Georgia,serif; font-size:2.3rem; font-weight:600;
    font-feature-settings:"lnum" 1; color:var(--txt) !important; }

/* Tableaux */
.tabwrap { overflow-x:auto; background:var(--surf); backdrop-filter:blur(10px); border:1px solid var(--trait);
    border-radius:12px; box-shadow:var(--ombre); margin:.4rem 0 1rem 0; }
table.tab { border-collapse:collapse; width:100%; font-size:.92rem; font-variant-numeric:tabular-nums; }
table.tab th { text-align:left; text-transform:uppercase; letter-spacing:.12em; font-size:.66rem; font-weight:600;
    color:var(--acc2); padding:13px 16px; border-bottom:1px solid var(--trait); background:var(--champ); white-space:nowrap; }
table.tab td { padding:11px 16px; border-bottom:1px solid var(--trait); color:var(--txt); }
table.tab tr:last-child td { border-bottom:none; }
table.tab tbody tr { transition:background .2s ease; }
table.tab tbody tr:hover td { background:var(--survol); }

/* Alertes, expanders, onglets */
[data-testid="stAlert"] { background:var(--surf2) !important; border:1px solid var(--trait); border-left:4px solid var(--acc);
    border-radius:12px; box-shadow:var(--ombre); }
[data-testid="stAlert"] *, [data-testid="stAlert"] p { color:var(--txt) !important; }
[data-testid="stAlert"] [data-testid="stAlertContainer"], [data-testid="stAlertContainer"] > div { background:transparent !important; }
[data-testid="stRadio"] [data-baseweb="radio"] > div:first-child { display:none !important; }
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) { border-left-color:#3FA27A; }
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) { border-left-color:#D9A441; }
[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) { border-left-color:#D0605E; }
[data-testid="stExpander"] { background:var(--surf); backdrop-filter:blur(10px); border:1px solid var(--trait); border-radius:12px;
    transition:border-color .5s ease, background-color .8s ease; }
[data-testid="stExpander"]:hover { border-color:var(--acc2); }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p { color:var(--txt) !important; cursor:pointer; }
[data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid var(--trait); }
button[role="tab"] { border-radius:8px 8px 0 0; transition:background .25s ease; }
button[role="tab"] p { color:var(--mut); font-weight:500; letter-spacing:.04em; }
button[role="tab"]:hover { background:var(--survol); }
button[role="tab"][aria-selected="true"] p { color:var(--txt); font-weight:600; }
[data-baseweb="tab-highlight"] { background:var(--acc2) !important; height:3px !important; }

/* Saisies, menus, fichiers */
input, textarea, [data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="base-input"] {
    background:var(--champ) !important; color:var(--txt) !important; border-color:var(--trait) !important; border-radius:10px !important; }
[data-baseweb="select"] * { color:var(--txt) !important; cursor:pointer; }
[data-baseweb="select"] > div, [data-baseweb="select"] > div > div { background:var(--champ) !important; }
[data-testid="stSelectbox"] [data-baseweb="select"] > div { background:var(--surf2) !important; border:1px solid var(--trait) !important; }
[data-baseweb="select"] svg { fill:var(--txt) !important; }
.react-aria-ComboBox > div { background:var(--surf2) !important; border:1px solid var(--trait) !important; border-radius:10px !important; }
.react-aria-ComboBox input { background:transparent !important; color:var(--txt) !important; -webkit-text-fill-color:var(--txt) !important; }
.react-aria-ComboBox button, .react-aria-ComboBox svg { color:var(--txt) !important; fill:var(--txt) !important; background:transparent !important; }
[role="listbox"], .react-aria-ListBox, .react-aria-Popover { background:var(--surf2) !important; color:var(--txt) !important; border:1px solid var(--trait) !important; }
[role="option"] { color:var(--txt) !important; }
[role="option"]:hover, [role="option"][data-focused="true"] { background:var(--survol) !important; }
div[data-baseweb="popover"], div[data-baseweb="popover"] ul, [data-baseweb="menu"] { background:var(--surf2) !important; color:var(--txt) !important; }
div[data-baseweb="popover"] li:hover { background:var(--survol) !important; }
[data-testid="stFileUploader"] section { background:var(--surf); backdrop-filter:blur(10px); border:1.5px dashed var(--acc2);
    border-radius:14px; transition:transform .3s ease, border-color .5s ease, box-shadow .5s ease, background-color .8s ease; }
[data-testid="stFileUploader"] section:hover { transform:translateY(-3px); border-color:var(--acc); box-shadow:var(--ombre); }
[data-testid="stFileUploader"] section, [data-testid="stFileUploader"] section small, [data-testid="stFileUploader"] section span { color:var(--txt) !important; }
[data-testid="stProgress"] [role="progressbar"] > div { background:var(--acc) !important; }

/* Boutons */
.stButton button, .stDownloadButton button, [data-testid="stFileUploader"] button { background:var(--btn) !important; color:#FFFFFF !important;
    border:none !important; border-radius:10px !important; padding:.65rem 1.4rem !important; font-weight:500 !important;
    letter-spacing:.06em; cursor:pointer; transition:transform .25s ease, box-shadow .25s ease, filter .25s ease; }
.stButton button:hover, .stDownloadButton button:hover, [data-testid="stFileUploader"] button:hover { transform:translateY(-3px);
    box-shadow:0 12px 28px rgba(47,99,184,.45); filter:brightness(1.12); }
.stButton button:active, .stDownloadButton button:active { transform:translateY(0); }
[data-testid="stArrowVegaLiteChart"], [data-testid="stVegaLiteChart"] { filter:$graphique; }

/* Accueil : texte directement sur la photo, sans cadre */
.intro { min-height:56vh; display:flex; flex-direction:column; align-items:center; justify-content:center;
    text-align:center; padding:2.5rem 0 3rem 0; }
.intro .kicker { font-size:.8rem; letter-spacing:.42em; color:var(--acc2); font-weight:500; }
.intro .titre-hero { font-family:'Cormorant Garamond',Georgia,serif; font-size:clamp(3.4rem, 7.4vw, 7rem); font-weight:600; line-height:1.02;
    color:var(--txt); margin:22px 0 28px 0; letter-spacing:-0.015em; max-width:none; text-wrap:balance; }
.intro p { color:var(--txt); opacity:.88; font-size:1.35rem; font-weight:300; line-height:1.65; max-width:64ch; margin:0 auto; }
.intro .filet { width:110px; height:3px; background:linear-gradient(90deg,var(--acc),var(--acc2)); margin:36px auto 0 auto; border-radius:2px; transition:width .5s ease; }
.intro:hover .filet { width:280px; }
.puce { display:inline-block; background:var(--survol); color:var(--acc); border:1px solid var(--trait); border-radius:30px; padding:5px 16px; font-size:.86rem; font-weight:500; margin-bottom:14px; }
.etapes, .grille { display:grid; gap:16px; margin-bottom:10px; }
.etapes { grid-template-columns:repeat(3,1fr); }
.grille { grid-template-columns:repeat(2,1fr); }
.etape, .carte { background:var(--surf); backdrop-filter:blur(12px); border:1px solid var(--trait); border-radius:16px; padding:22px 24px;
    box-shadow:var(--ombre); transition:transform .35s ease, box-shadow .6s ease, border-color .6s ease, background-color .8s ease, color .8s ease; }
.etape:hover, .carte:hover { transform:translateY(-7px); border-color:var(--acc2); box-shadow:0 22px 48px rgba(0,0,0,.32); }
.etape .num { display:inline-block; width:34px; height:34px; line-height:34px; text-align:center; border-radius:50%; background:var(--acc); color:#FFFFFF; font-weight:600; margin-bottom:12px; }
.etape b { display:block; font-size:1.08rem; font-weight:600; margin-bottom:4px; color:var(--txt); }
.etape span, .carte p { color:var(--mut); font-size:.97rem; }
.carte { border-top:3px solid var(--acc); }
.carte .idx { font-family:'Cormorant Garamond',Georgia,serif; font-size:3rem; line-height:1; color:var(--acc2); font-weight:600; }
.carte h4 { font-size:2rem; color:var(--txt); margin:10px 0 8px 0; font-weight:600; }
.carte .statut { font-size:.68rem; letter-spacing:.2em; color:var(--acc); font-weight:600; margin-top:6px; }
@media (max-width:900px) { .etapes, .grille { grid-template-columns:1fr; } .intro .titre-hero { font-size:3.4rem; }
    :is(.element-container, [data-testid="stElementContainer"]):has(.marq) + div { padding:.6rem 1rem; } }
</style>
""")


def _chemin(*noms):
    for nom in noms:
        for ext in EXTENSIONS:
            p = DOSSIER / f"{nom}.{ext}"
            if p.exists():
                return p
    return None


@st.cache_resource
def _data_uri(chemin):
    """Charge l'image, la réduit à 1600 px de large et l'encode pour le CSS."""
    im = Image.open(chemin).convert("RGB")
    if im.width > 1600:
        im = im.resize((1600, round(im.height * 1600 / im.width)))
    buf = BytesIO()
    im.save(buf, "JPEG", quality=80, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _images():
    sombre = _chemin("fonddark", "fond")
    clair = _chemin("fondlight", "fonddark", "fond")
    return (_data_uri(str(sombre)) if sombre else ""), (_data_uri(str(clair)) if clair else "")


def css(mode):
    img_sombre, img_clair = _images()
    return CSS.substitute(image_sombre=img_sombre, image_clair=img_clair,
                          voile_sombre=VOILE_SOMBRE, voile_clair=VOILE_CLAIR, **PALETTES[mode])
