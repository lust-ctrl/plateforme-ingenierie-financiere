from io import BytesIO
import pandas as pd
import streamlit as st
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

RUBRIQUES = [
    ("BILAN : ACTIF", None),
    ("Total actif", "total_actif"),
    ("BILAN : PASSIF", None),
    ("Capital social", "capital"),
    ("Réserves, primes et report à nouveau", "reserves"),
    ("Résultat net de l'exercice", "rn"),
    ("Total capitaux propres", "cp"),
    ("Dettes de financement (emprunts, dettes subordonnées)", "dettes_fin"),
    ("Total passif", "total_passif"),
    ("COMPTE DE PRODUITS ET CHARGES (facultatif)", None),
    ("Résultat d'exploitation", "rex"),
    ("Charges financières (charges d'intérêts)", "ch_fin"),
    ("Dotations aux amortissements", "dotations"),
]
INFOS = ["Dénomination", "Nombre d'actions", "Valeur nominale (MAD)", "Cours de référence (MAD)", "Date de clôture",
         "Société cotée (Oui/Non)", "PER sectoriel", "VE/EBE sectoriel", "Taux de marché (%)", "Taux d'impôt (%)"]
REQUIS = ["capital", "cp", "dettes_fin", "total_actif", "total_passif", "rn"]
LIBELLES = {k: lib for lib, k in RUBRIQUES if k}


def modele_excel():
    wb = Workbook()
    ws = wb.active
    ws.title = "Etats de synthese"
    ws.append(["Rubrique", "Exercice N", "Exercice N-1"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="14233A")
    for lib, cle in RUBRIQUES:
        ws.append([lib])
        if cle is None:
            ws.cell(ws.max_row, 1).font = Font(bold=True)
    ws.column_dimensions["A"].width = 58
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 20
    wi = wb.create_sheet("Informations")
    wi.append(["Information", "Valeur"])
    for cell in wi[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="14233A")
    for i in INFOS:
        wi.append([i])
    wi.column_dimensions["A"].width = 34
    wi.column_dimensions["B"].width = 24
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def lire(fichier):
    df = pd.read_excel(fichier, sheet_name="Etats de synthese")
    df.columns = ["Rubrique", "N", "N1"]
    cle = {lib: k for lib, k in RUBRIQUES if k}
    N, N1 = {}, {}
    for _, r in df.iterrows():
        k = cle.get(str(r["Rubrique"]).strip())
        if k:
            N[k] = pd.to_numeric(r["N"], errors="coerce")
            N1[k] = pd.to_numeric(r["N1"], errors="coerce")
    di = pd.read_excel(fichier, sheet_name="Informations")
    di.columns = ["Information", "Valeur"]
    info = {str(a).strip(): b for a, b in zip(di["Information"], di["Valeur"])}
    return N, N1, info


def controler(N, info):
    manquants = [LIBELLES[k] for k in REQUIS if pd.isna(N.get(k))]
    manquants += [i for i in INFOS[:3] if pd.isna(info.get(i))]
    if manquants:
        return None, manquants
    ctrl = [(abs(N["total_actif"] - N["total_passif"]) < 1, "Le total de l'actif est égal au total du passif.")]
    if not pd.isna(N.get("reserves")):
        ecart = abs(N["cp"] - (N["capital"] + N["reserves"] + N["rn"]))
        ctrl.append((ecart < 1, "Les capitaux propres égalent capital + réserves + résultat net."))
    ctrl.append((abs(N["capital"] - info["Nombre d'actions"] * info["Valeur nominale (MAD)"]) < 1,
                 "Le capital social égale le nombre d'actions multiplié par la valeur nominale."))
    return ctrl, []


def ratios(N):
    r = {
        "Autonomie financière (CP / total passif)": N["cp"] / N["total_passif"],
        "Endettement (dettes de financement / CP)": N["dettes_fin"] / N["cp"],
        "Rentabilité des capitaux propres (ROE)": N["rn"] / N["cp"],
        "Rentabilité de l'actif (ROA)": N["rn"] / N["total_actif"],
    }
    if not pd.isna(N.get("rex")) and not pd.isna(N.get("ch_fin")) and N["ch_fin"]:
        r["Couverture des charges financières (x)"] = N["rex"] / N["ch_fin"]
    return r


def courant():
    return st.session_state.get("etats")


def afficher():
    st.title("États de synthèse")
    st.write("Téléchargez le modèle, complétez le bilan et le CPC, puis chargez le fichier. "
             "Toute la plateforme travaille ensuite à partir de ces états.")
    st.download_button("Télécharger le modèle Excel", modele_excel(), file_name="modele_etats_de_synthese.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    fichier = st.file_uploader("Charger l'état de synthèse complété", type=["xlsx"])
    if fichier is None:
        st.info("Aucun fichier chargé.")
        return
    try:
        N, N1, info = lire(fichier)
    except Exception as err:
        st.error(f"Lecture impossible : {err}. Utilisez le modèle sans changer les noms des feuilles.")
        return
    ctrl, manquants = controler(N, info)
    if manquants:
        st.error("Rubriques obligatoires non renseignées : " + ", ".join(manquants))
        return

    st.session_state["etats"] = dict(N=N, N1=N1, info=info, controles=ctrl)
    st.success(f"État de synthèse chargé : {info['Dénomination']}")
    for ok, msg in ctrl:
        (st.success if ok else st.warning)(("Conforme : " if ok else "À corriger : ") + msg)

    st.subheader("Ratios calculés")
    rn_, rn1 = ratios(N), (ratios(N1) if all(not pd.isna(N1.get(k)) for k in REQUIS) else {})
    cols = st.columns(len(rn_))
    for col, (nom, val) in zip(cols, rn_.items()):
        suffixe = "x" if "(x)" in nom else " %"
        mult = 1 if "(x)" in nom else 100
        delta = None
        if nom in rn1:
            delta = f"{(val - rn1[nom]) * mult:+.2f}".replace(".", ",") + " vs N-1"
        col.metric(nom.split(" (")[0], f"{val * mult:.2f}".replace(".", ",") + suffixe, delta)