"""Chargement des documents (PDF, Word, Excel) et contrôle de cohérence des états de synthèse."""
from io import BytesIO

import pandas as pd
import streamlit as st

from modules import lecteur

INFOS = ["Dénomination", "Nombre d'actions", "Valeur nominale (MAD)", "Cours de référence (MAD)", "Date de clôture",
         "Société cotée (Oui/Non)", "PER sectoriel", "VE/EBE sectoriel", "Taux de marché (%)", "Taux d'impôt (%)"]
LIBELLES = lecteur.LIBELLES
REQUIS = lecteur.REQUIS


def fmt(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def modele_excel():
    """Modèle Excel (facultatif) : la plateforme lit aussi les PDF et les documents Word."""
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Etats de synthese"
    ws.append(["Rubrique", "Exercice N", "Exercice N-1"])
    for k in ("total_actif", "capital", "reserves", "rn", "cp", "dettes_fin", "total_passif", "rex", "ch_fin", "dotations"):
        ws.append([LIBELLES[k], None, None])
    wi = wb.create_sheet("Informations")
    wi.append(["Information", "Valeur"])
    for i in INFOS:
        wi.append([i, None])
    b = BytesIO()
    wb.save(b)
    return b.getvalue()


def controler(N, info):
    """Contrôles de cohérence. Retourne une liste de dict(libelle, ok, detail)."""
    c = []
    ta, tp = N.get("total_actif"), N.get("total_passif")
    if ta is not None and tp is not None:
        ok = abs(ta - tp) <= max(1.0, 0.001 * abs(tp))
        c.append(dict(libelle="Équilibre du bilan (total actif = total passif)", ok=ok,
                      detail=f"Actif {fmt(ta)} MAD ; passif {fmt(tp)} MAD"))
    if all(k in N for k in ("capital", "cp", "rn")):
        somme = N["capital"] + N.get("reserves", 0.0) + N["rn"]
        ok = abs(somme - N["cp"]) <= max(1.0, 0.02 * abs(N["cp"]))
        c.append(dict(libelle="Capitaux propres = capital + réserves + résultat net", ok=ok,
                      detail=f"Somme {fmt(somme)} MAD ; capitaux propres déclarés {fmt(N['cp'])} MAD"))
    if "cp" in N and "total_passif" in N:
        c.append(dict(libelle="Capitaux propres inférieurs ou égaux au total passif", ok=N["cp"] <= N["total_passif"],
                      detail=f"{fmt(N['cp'] / N['total_passif'] * 100, 1)} % du passif"))
    if "cp" in N:
        c.append(dict(libelle="Capitaux propres positifs", ok=N["cp"] > 0, detail=f"{fmt(N['cp'])} MAD"))
    n = info.get("Nombre d'actions")
    vn = info.get("Valeur nominale (MAD)")
    if n and vn and "capital" in N:
        ok = abs(float(n) * float(vn) - N["capital"]) <= 0.02 * N["capital"]
        c.append(dict(libelle="Capital = nombre d'actions × valeur nominale", ok=ok,
                      detail=f"{fmt(float(n))} × {fmt(float(vn), 2)} = {fmt(float(n) * float(vn))} MAD ; capital {fmt(N['capital'])} MAD"))
    return c


def ratios(N):
    out = {}
    if N.get("cp") and N.get("total_passif"):
        out["Autonomie financière"] = N["cp"] / N["total_passif"]
    if N.get("cp") and N.get("dettes_fin") is not None:
        out["Endettement (dettes de financement / CP)"] = N["dettes_fin"] / N["cp"]
    if N.get("cp") and N.get("rn") is not None:
        out["Rentabilité des capitaux propres"] = N["rn"] / N["cp"]
    if N.get("rex") is not None and N.get("ch_fin"):
        out["Couverture des charges financières"] = N["rex"] / N["ch_fin"]
    return out


def courant():
    return st.session_state.get("etats")


def operation_courante():
    return st.session_state.get("operation")


def _construire(r):
    """Transforme le résultat du lecteur en objet de session."""
    return dict(N=r["N"], N1=r["N1"], info=r["info"], src_info=r.get("src_info", {}), trace=r["trace"],
                deduit=r.get("deduit", []), manquants=r["manquants"], unite=r["unite"], source=r["source"],
                referentiel=r.get("referentiel"), variantes=r.get("variantes"),
                controles=controler(r["N"], r["info"]))


def traiter(fichiers):
    """Lit chaque fichier : états de synthèse et/ou note d'opération. Retourne la liste des messages."""
    msgs = []
    for f in fichiers:
        try:
            texte, _ = lecteur.lire_brut(f)
        except Exception as e:
            if isinstance(e, ImportError):
                msgs.append(("erreur", f"{f.name} : un module de lecture est absent de votre installation ({e}). "
                             "Dans le Terminal : .venv\\Scripts\\python -m pip install pypdf python-docx openpyxl, puis relancez l'application."))
            else:
                msgs.append(("erreur", f"{f.name} : lecture impossible ({type(e).__name__} : {e})."))
            continue
        if len(texte.strip()) < 50:
            msgs.append(("alerte", f"{f.name} : aucun texte extrait. Le PDF est probablement une image scannée (non lisible sans OCR)."))
            continue
        cl = lecteur.classer_document(texte)
        pris = False
        if cl["etats"] or f.name.lower().endswith(("xlsx", "xlsm")):
            try:
                r = lecteur.lire_etats(f)
            except Exception as e:
                r = None
                msgs.append(("erreur", f"{f.name} : lecture des états impossible ({e})"))
            if r and len(r["N"]) >= 3:
                st.session_state["etats"] = _construire(r)
                msgs.append(("ok", f"{f.name} : états de synthèse lus ({len(r['N'])} rubriques, unité : {r['unite']})."))
                pris = True
        if cl["operation"]:
            op = lecteur.lire_operation(f)
            st.session_state["operation"] = op
            msgs.append(("ok", f"{f.name} : note d'opération reconnue ({_nom_type(op['type'])}, {op['champs_trouves']} informations extraites)."))
            pris = True
        if not pris and cl["etats"]:
            msgs.append(("alerte", f"{f.name} : états détectés mais trop peu de rubriques reconnues ({len(r['N']) if r else 0}). "
                         "Vérifiez que le document contient bien le bilan et le CPC en texte."))
        elif not pris:
            msgs.append(("alerte", f"{f.name} : aucun état de synthèse ni note d'opération reconnu dans ce document."))
    return msgs


def _nom_type(t):
    return {"emprunt": "emprunt obligataire", "augmentation": "augmentation de capital", "ipo": "introduction en bourse",
            "fa": "fusion-acquisition"}.get(t, "opération non identifiée")


def afficher():
    st.title("Documents")
    st.write("Déposez un ou plusieurs documents, de n'importe quel format : **PDF, Word ou Excel**. La plateforme reconnaît "
             "seule le contenu : états de synthèse (bilan et CPC) pour calculer les opérations possibles, ou note d'opération "
             "déjà rédigée pour l'étudier, proposer d'autres scénarios et en faire la synthèse.")
    fichiers = st.file_uploader("Documents (PDF, Word, Excel, CSV, TXT)", type=list(lecteur.EXTENSIONS), accept_multiple_files=True)
    if fichiers:
        sig = tuple((f.name, f.size) for f in fichiers)
        if st.session_state.get("sig_fichiers") != sig:
            st.session_state["msgs_lecture"] = traiter(fichiers)
            st.session_state["sig_fichiers"] = sig
    for niveau, m in st.session_state.get("msgs_lecture", []):
        {"ok": st.success, "alerte": st.warning, "erreur": st.error}[niveau](m)
    with st.expander("Pas de document sous la main : modèle Excel et exemples"):
        st.download_button("Télécharger le modèle Excel vierge", modele_excel(), "modele_etats_synthese.xlsx")
        st.caption("Les états de synthèse d'un PDF ou d'un Word au format comptable marocain (bilan, CPC) sont lus directement ; "
                   "le modèle Excel n'est qu'une facilité.")

    e = courant()
    if e is not None:
        _afficher_etats(e)
    op = operation_courante()
    if op is not None:
        _afficher_operation(op)
    if e is None and op is None:
        st.info("Aucun document chargé pour le moment.")


def _afficher_etats(e):
    st.markdown("### États de synthèse lus")
    var = e.get("variantes") or {}
    if len(var) > 1:
        noms = list(var)
        choix = st.radio("Ce document contient plusieurs référentiels comptables : lequel utiliser ?", noms,
                         index=noms.index(e["referentiel"]) if e.get("referentiel") in noms else 0, horizontal=True, key="ref_choisi")
        if choix != e.get("referentiel"):
            r2 = dict(var[choix])
            r2["variantes"] = var
            st.session_state["etats"] = _construire(r2)
            st.rerun()
        st.caption("Comptes sociaux : l'émetteur seul (norme CGNC, en dirhams). Comptes consolidés : le groupe (normes IFRS, en millions de dirhams). "
                   "Le choix modifie tous les calculs.")
    st.caption(f"Source : {e['source']} (référentiel : {e.get('referentiel') or 'non précisé'} ; unité détectée : {e['unite']} ; valeurs converties en dirhams).")
    N, info = e["N"], e["info"]
    c = st.columns(4)
    r = ratios(N)
    for col, (k, v) in zip(c, r.items()):
        col.metric(k, (f"{v:.2f}" if "Couverture" in k else f"{v * 100:.1f} %").replace(".", ","))
    t = e["trace"].copy()
    t = t.rename(columns={"Valeur_N": "Exercice N (MAD)", "Valeur_N1": "Exercice N-1 (MAD)", "Source": "Ligne lue dans le document"})
    for col in ("Exercice N (MAD)", "Exercice N-1 (MAD)"):
        t[col] = t[col].map(lambda v: "" if pd.isna(v) else fmt(v))
    st.dataframe(t)
    if e["deduit"]:
        st.info("Valeurs déduites : " + " ; ".join(e["deduit"]) + ".")
    if e["manquants"]:
        st.warning("Rubriques non retrouvées : " + ", ".join(e["manquants"]) + ". Les calculs qui en dépendent sont limités.")
    st.markdown("### Contrôles de cohérence")
    for ctl in e["controles"]:
        (st.success if ctl["ok"] else st.error)(f"{ctl['libelle']} : {ctl['detail']}")
    with st.expander("Informations sur la société (source de chaque valeur)"):
        st.dataframe(pd.DataFrame([dict(Information=k, Valeur=str(v), Source=e["src_info"].get(k, "")) for k, v in info.items()]))
        st.caption("Pour imposer une valeur de marché (PER sectoriel, taux de marché, cotation), ajoutez-la dans la feuille "
                   "« Informations » du modèle Excel ; sinon des hypothèses affichées sont utilisées.")


def _afficher_operation(op):
    st.markdown("### Opération identifiée dans le document")
    cles = [("Émetteur", "emetteur"), ("Type d'opération", "type"), ("Montant maximum (MAD)", "montant_max"),
            ("Valeur nominale (MAD)", "nominal"), ("Nombre maximum de titres", "nb_titres"), ("Visa AMMC", "visa"),
            ("Date du visa", "date_visa"), ("Souscription", "souscription"), ("Date de jouissance", "jouissance"),
            ("Cotation", "cotation"), ("Allocation", "allocation"), ("Garantie", "garantie"), ("Frais estimés", "frais_pct")]
    rows = []
    for lab, k in cles:
        v = op.get(k)
        if v is None:
            continue
        if k == "type":
            v = _nom_type(v)
        elif isinstance(v, float) and k == "frais_pct":
            v = f"{v * 100:.2f} % HT"
        elif isinstance(v, (int, float)):
            v = fmt(v)
        rows.append({"Caractéristique": lab, "Valeur lue": v})
    st.dataframe(pd.DataFrame(rows))
    if op.get("tranches"):
        t = pd.DataFrame([dict(Tranche=x["code"], Maturité=f"{x['maturite']} ans" if x["maturite"] else "",
                               Taux=x["taux_type"] or "", Plafond=fmt(x["plafond"]) if x["plafond"] else "",
                               Titres_max=fmt(x.get("titres_max", 0)) if x.get("titres_max") else "",
                               Prime_de_risque=f"{fmt(x['prime_min'])} à {fmt(x['prime_max'])} pb" if x["prime_min"] is not None else "",
                               Remboursement=x["remboursement"] or "") for x in op["tranches"]])
        st.dataframe(t.rename(columns={"Titres_max": "Titres max.", "Prime_de_risque": "Prime de risque"}))
    if op.get("objectif"):
        with st.expander("Objectif de l'opération (extrait du document)"):
            st.write(op["objectif"])
    st.caption("Ouvrez l'onglet « Opération existante » pour étudier ce scénario et obtenir des scénarios alternatifs.")
