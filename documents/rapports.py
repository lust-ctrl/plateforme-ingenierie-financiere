"""Documents Word et PDF au thème soigné, générés à partir d'un même modèle de contenu.

Un document est une liste de blocs :
  ("h1", txt) ("h2", txt) ("p", txt) ("puces", [txt]) ("tableau", DataFrame) ("encadre", titre, txt, ton)
  ("kv", [(cle, valeur)]) ("image", png_bytes) ("saut",)
"""
import datetime as dt
import re
from io import BytesIO

import pandas as pd

from documents import formules as F

MARQUE = "VALORA"
SLOGAN = "Du bilan à l'opération : la décision financière, démontrée."
MARINE, BLEU, BEIGE, SABLE, GRIS = "0B1F3A", "1F4F94", "A08A5E", "F3EEE3", "5A6472"
TONS = {"ok": "2E7D5B", "warn": "B7791F", "ko": "A23B3B", "info": BLEU}


def fmt(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=1):
    return fmt(x * 100, d) + " %"


def aujourd_hui():
    return dt.date.today().strftime("%d/%m/%Y")


# ------------------------------------------------------------------ graphiques statiques (matplotlib)
def _png(fig):
    b = BytesIO()
    fig.savefig(b, format="png", dpi=200, bbox_inches="tight", facecolor="white")
    import matplotlib.pyplot as plt
    plt.close(fig)
    return b.getvalue()


def png_barres(etiquettes, valeurs, titre, couleurs=None, fmt_val="{:.0f}"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.6, 2.9))
    bars = ax.bar(etiquettes, valeurs, color=couleurs or "#" + BLEU, width=0.55)
    ax.set_title(titre, loc="left", fontsize=11, color="#" + MARINE, fontweight="bold")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="x", labelsize=8, colors="#" + GRIS)
    ax.tick_params(axis="y", labelsize=8, colors="#" + GRIS)
    ax.yaxis.grid(True, color="#E4DFD2", linewidth=0.7)
    ax.set_axisbelow(True)
    for b_, v in zip(bars, valeurs):
        ax.text(b_.get_x() + b_.get_width() / 2, b_.get_height(), fmt_val.format(v), ha="center", va="bottom", fontsize=8, color="#" + MARINE)
    return _png(fig)


def png_echeancier(df):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.6, 2.9))
    ax.bar(df["Année"], df["Intérêt"] / 1e6, color="#" + BEIGE, label="Intérêts", width=0.6)
    ax.bar(df["Année"], df["Amortissement"] / 1e6, bottom=df["Intérêt"] / 1e6, color="#" + BLEU, label="Capital", width=0.6)
    ax.set_title("Échéancier (millions de MAD)", loc="left", fontsize=11, color="#" + MARINE, fontweight="bold")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.yaxis.grid(True, color="#E4DFD2", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8)
    ax.tick_params(labelsize=8, colors="#" + GRIS)
    return _png(fig)


# ------------------------------------------------------------------ construction des contenus
NOMS = {"emprunt": "Emprunt obligataire", "augmentation": "Augmentation de capital", "ipo": "Introduction en bourse",
        "fa": "Fusion-acquisition"}


def _kv(op, d):
    if op == "emprunt":
        return [("Émetteur", d["emetteur"]), ("Montant", fmt(d["N"]) + " MAD"), ("Valeur nominale", fmt(d["vn"]) + " MAD"),
                ("Nombre de titres", fmt(d["N"] / d["vn"])), ("Maturité", f"{d['n']} ans"), ("Remboursement", d["mode"]),
                ("Taux facial", pct(d["c"], 2)), ("Taux de rendement actuariel", pct(d["tra"], 3)),
                ("Coût effectif (frais compris)", pct(d["tre"], 3)), ("Duration", f"{F.fmt(d['dur'])} ans"),
                ("Intérêts totaux", fmt(d["interets"]) + " MAD")]
    if op == "augmentation":
        return [("Émetteur", d["emetteur"]), ("Montant levé", fmt(d["montant"]) + " MAD"), ("Actions nouvelles", fmt(d["n"])),
                ("Prix d'émission", F.fmt(d["Pe"]) + " MAD"), ("Parité", d["parite"]), ("Décote sur le cours", pct(d["decote"], 1)),
                ("Prix théorique ex-droit", F.fmt(d["prix_ex"]) + " MAD"), ("Valeur du droit préférentiel", F.fmt(d["dps"]) + " MAD"),
                ("Dilution", pct(d["dilution"]))]
    if op == "ipo":
        return [("Émetteur", d["emetteur"]), ("Prix d'offre", F.fmt(d["prix"]) + " MAD"), ("Décote d'introduction", pct(d["decote"], 1)),
                ("Actions offertes", fmt(d["X"])), ("dont actions nouvelles", fmt(d["n_new"])), ("dont actions cédées", fmt(d["n_cess"])),
                ("Produit brut", fmt(d["brut"]) + " MAD"), ("Produit net pour la société", fmt(d["net"]) + " MAD"),
                ("Flottant", pct(d["flottant"])), ("PER implicite", F.fmt(d["per_impl"]))]
    return [("Acquéreur", d["acq"]), ("Cible", d["cible"]), ("Prix payé", fmt(d["prix"]) + " MAD"), ("Prime de contrôle", pct(d["prime"], 0)),
            ("Part en numéraire", pct(d["cash"], 0)), ("Actions émises", fmt(d["n_new"])), ("Relution du BPA", pct(d["relution"])),
            ("Goodwill", fmt(d["goodwill"]) + " MAD"), ("Endettement pro forma", pct(d["end_pf"], 0))]


def communique(res, op, idx=0):
    """Communiqué de presse : ton neutre et informatif, sans avis."""
    s = res["scenarios"][op][idx]
    d = s["d"]
    nom = res["S"]["nom"]
    titre = {"emprunt": lambda: f"{nom} lance un emprunt obligataire de {fmt(d['N'] / 1e6)} millions de dirhams",
             "augmentation": lambda: f"{nom} annonce une augmentation de capital de {fmt(d['montant'] / 1e6)} millions de dirhams",
             "ipo": lambda: f"{nom} annonce son introduction à la Bourse de Casablanca",
             "fa": lambda: f"{d['acq']} annonce l'acquisition de {d['cible']}"}[op]()
    corps = {
        "emprunt": lambda: f"{nom} annonce le lancement d'une émission obligataire d'un montant de {fmt(d['N'])} dirhams, d'une maturité de {d['n']} ans, "
                   f"à un taux facial de {pct(d['c'], 2)}. Les fonds levés contribueront au financement du développement de la société.",
        "augmentation": lambda: f"{nom} annonce le lancement d'une augmentation de capital en numéraire avec maintien du droit préférentiel de souscription, "
                        f"d'un montant de {fmt(d['montant'])} dirhams, par émission de {fmt(d['n'])} actions nouvelles au prix de {F.fmt(d['Pe'])} dirhams "
                        f"({d['parite']}).",
        "ipo": lambda: f"{nom} annonce son projet d'introduction à la Bourse de Casablanca au prix de {F.fmt(d['prix'])} dirhams par action, "
               f"pour un flottant de {pct(d['flottant'])} du capital.",
        "fa": lambda: f"{d['acq']} annonce son projet d'acquisition de {d['cible']} pour un prix de {fmt(d['prix'])} dirhams.",
    }[op]()
    return dict(type="Communiqué de presse", titre=titre, sous_titre=NOMS[op], societe=nom, blocs=[
        ("encadre", "Projet de communiqué", "Sous réserve de l'obtention du visa de l'Autorité Marocaine du Marché des Capitaux (AMMC) et des autorisations requises.", "info"),
        ("p", corps),
        ("h2", "Principales caractéristiques"), ("kv", _kv(op, d)),
        ("h2", "Cadre de l'opération"),
        ("p", "L'opération est réalisée dans le respect de la loi n° 44-12 relative à l'appel public à l'épargne et des circulaires de l'AMMC. "
              "Le prospectus, composé de la note d'opération et du document de référence, est mis à la disposition du public après obtention du visa."),
        ("p", "Ce communiqué est diffusé à titre d'information. Il ne constitue ni une offre de souscription ni un conseil en investissement."),
    ])


def note(res, op, idx=0, regl=None):
    """Note d'analyse et de recommandation (avis, calculs détaillés, scores expliqués)."""
    from modules import diagnostic, moteur
    from documents import avis as av
    s = res["scenarios"][op][idx]
    d, a = s["d"], s["avis"]
    S = res["S"]
    nom = S["nom"]
    B = []
    tone = {"Favorable": "ok", "Favorable sous conditions": "warn", "Réservé": "ko"}[a["verdict"]]
    B += [("h1", "1. Synthèse et recommandation"),
          ("encadre", f"Avis : {a['verdict']}", a["synthese"] + " " + a["recommandation"], tone),
          ("p", f"Opération recommandée : {NOMS[res['reco']]}." if res["reco"] else ""),
          ("p", moteur.phrase_classement(res))]
    # société
    m = res["m"]
    B += [("h1", "2. Situation financière de la société"),
          ("tableau", pd.DataFrame([["Autonomie financière", pct(m["aut"])], ["Endettement (dettes de financement / CP)", pct(m["endet"], 0)],
                                    ["Rentabilité des capitaux propres", pct(m["roe"])],
                                    ["Couverture des charges financières", "n.c." if m["couv"] is None else F.fmt(m["couv"]) + " x"],
                                    ["Levier (dettes / EBE)", "n.c." if m["lev"] is None else F.fmt(m["lev"]) + " x"]], columns=["Indicateur", "Valeur"]))]
    # diagnostic
    B += [("h1", "3. Diagnostic et choix de l'opération"),
          ("p", "Chaque opération est notée selon des critères explicites : score = points obtenus / points évaluables. "
                "L'opération recommandée est celle dont le meilleur scénario a le verdict le plus favorable ; en cas d'égalité, le score de diagnostic puis le score du scénario départagent."),
          ("tableau", moteur.table_classement(res))]
    t, f = diagnostic.tableau_score(res["crit"][op])
    B += [("h2", f"Détail du score de diagnostic : {NOMS[op]}"), ("tableau", t[["Critère", "Valeur mesurée", "Seuil", "Résultat", "Poids", "Points"]]), ("p", f)]
    # scénario
    B += [("h1", "4. Scénario retenu"), ("p", f"Paramètres : {s['params']}."), ("kv", _kv(op, d))]
    if op == "emprunt":
        B += [("tableau", d["echeancier"].head(15)), ("image", png_echeancier(d["flux"]))]
    else:
        B.append(("tableau", d["tableau"]))
    if op == "emprunt":
        pass
    elif op == "augmentation":
        B.append(("image", png_barres(["Avant", "Après"], [d["aut_av"] * 100, d["aut_ap"] * 100], "Autonomie financière (%)", fmt_val="{:.1f}")))
    elif op == "ipo":
        B.append(("image", png_barres(["Existants avant", "Existants après", "Flottant"], [100, d["existants"] * 100, d["flottant"] * 100], "Répartition du capital (%)", fmt_val="{:.1f}")))
    else:
        B.append(("image", png_barres(["BPA avant", "BPA pro forma"], [d["bpa_av"], d["bpa_pf"]], "BPA de l'acquéreur (MAD)", fmt_val="{:.2f}")))
    # calculs
    fm = F.calculs(op, d)
    B += [("h1", "5. Calculs détaillés"), ("p", "Chaque indicateur est présenté avec sa formule, son application numérique et sa lecture."),
          ("tableau", fm[["Indicateur", "Formule", "Application", "Résultat"]])]
    if op == "emprunt":
        B += [("h2", "Sensibilité au taux de marché"), ("tableau", d["scen"])]
    # comparaison
    top = res["scenarios"][op][:6]
    B += [("h1", "6. Comparaison avec les autres scénarios"),
          ("tableau", pd.DataFrame([[i + 1, x["params"], x["avis"]["verdict"], f"{x['avis']['n_ok']} / {x['avis']['n_eval']}"] for i, x in enumerate(top)],
                                   columns=["N°", "Scénario", "Verdict", "Critères satisfaits"]))]
    if op in ("emprunt", "augmentation", "ipo", "fa"):
        B.append(("image", png_barres([f"S{i + 1}" for i in range(len(top))], [x["score"] * 100 for x in top], "Score des meilleurs scénarios (%)")))
    # avis
    B += [("h1", "7. Avis détaillé"), ("tableau", av.tableau_criteres(a)), ("p", av.explication_score(a))]
    if a["forces"]:
        B += [("h2", "Points forts"), ("puces", a["forces"])]
    if a["vigilances"]:
        B += [("h2", "Points de vigilance"), ("puces", a["vigilances"]), ("h2", "Recommandations"), ("puces", a["recos"])]
    # réglementation
    if regl:
        B += [("h1", "8. Cadre réglementaire"), ("tableau", pd.DataFrame(regl["textes"], columns=["Texte", "Portée"])),
              ("puces", regl["dossier"])]
    B.append(("p", "Les hypothèses de marché (PER, taux, impôt) sont indiquées dans la plateforme ; la note ne constitue pas une offre ni un conseil en investissement."))
    return dict(type="Note d'analyse et de recommandation", titre=f"{NOMS[op]} : {nom}", sous_titre=s["params"], societe=nom, blocs=B)


def note_existante(a, op, texte, eclairage=None):
    """Note de synthèse sur une opération déjà rédigée."""
    from modules import operation_existante as oe
    B = [("h1", "1. Synthèse"), ("encadre", "Synthèse de l'étude", texte, "info"),
         ("h1", "2. Caractéristiques relevées dans le document"),
         ("kv", [(k, v) for k, v in [("Émetteur", op.get("emetteur")), ("Montant maximal", fmt(op["montant_max"]) + " MAD" if op.get("montant_max") else None),
                                     ("Valeur nominale", fmt(op["nominal"]) + " MAD" if op.get("nominal") else None),
                                     ("Visa AMMC", op.get("visa")), ("Date du visa", op.get("date_visa")), ("Souscription", op.get("souscription")),
                                     ("Date de jouissance", op.get("jouissance")), ("Allocation", op.get("allocation")),
                                     ("Garantie", op.get("garantie")), ("Frais estimés", pct(op["frais_pct"], 2) if op.get("frais_pct") else None)] if v]),
         ("tableau", pd.DataFrame([[t["code"], f"{t['maturite']} ans", t["type"], oe.pct(t["ref"]), f"{fmt(t['pmin'] * 1e4)} à {fmt(t['pmax'] * 1e4)} pb",
                                    oe.pct(t["taux_min"]) + " à " + oe.pct(t["taux_max"]), fmt(t["plafond"])] for t in a["tr"]],
                                  columns=["Tranche", "Maturité", "Taux", "Référence", "Prime", "Taux facial attendu", "Plafond (MAD)"])),
         ("h1", "3. Scénario existant et alternatives"),
         ("tableau", pd.DataFrame([[f"S{i + 1}", s["nom"], f"{fmt(s['score'])} %", oe.pct(s["m"]["cout"]), oe.fmt(s["m"]["duree"]) + " ans",
                                    oe.pct(s["m"]["conc"], 0)] for i, s in enumerate(a["scenarios"])],
                                  columns=["N°", "Scénario", "Score", "Coût moyen", "Duration", "Pic de remboursement"])),
         ("image", png_barres([f"S{i + 1}" for i in range(len(a["scenarios"]))], [s["score"] for s in a["scenarios"]], "Score de chaque scénario (%)")),
         ("h1", "4. Score du scénario existant, critère par critère")]
    if eclairage:
        r_ = eclairage["res"]
        from modules import moteur as _m
        B = B[:-1] + [("h1", "4. Éclairage des états de synthèse"), ("tableau", eclairage["tab"]), ("p", eclairage["texte"]),
                      ("h2", "Classement des opérations pour cette société"), ("tableau", _m.table_classement(r_)),
                      ("h1", "5. Score du scénario existant, critère par critère")]
    ex = next(s for s in a["scenarios"] if s["existant"])
    B += [("tableau", oe.table_notes(ex["criteres"])[["Critère", "Valeur", "Seuil", "Résultat", "Poids", "Points"]]),
          ("p", f"Score = {ex['pts']} points obtenus / {ex['pts_max']} points évaluables = {fmt(ex['score'], 1)} %."),
          ("image", png_echeancier(ex["m"]["flux"])),
          ("p", "Hypothèse : taux faciaux = courbe de référence + milieu de la fourchette de prime. Les résultats d'adjudication ne figurent pas dans la note d'opération.")]
    return dict(type="Étude d'opération existante", titre=f"{op.get('emetteur') or 'Opération'} : étude du scénario existant",
                sous_titre=f"Emprunt obligataire de {fmt(a['montant'] / 1e9, 2)} milliards MAD", societe=op.get("emetteur") or "", blocs=B)


# ------------------------------------------------------------------ rendu Word
def _ombre(cell, couleur):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), couleur)
    tcPr.append(sh)


def _bordures(table, couleur="D9D2BF", epaisseur=4):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for nom in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{nom}")
        e.set(qn("w:val"), "single" if nom in ("top", "bottom", "insideH") else "nil")
        e.set(qn("w:sz"), str(epaisseur))
        e.set(qn("w:color"), couleur)
        b.append(e)
    tblPr.append(b)


def _champ_page(par):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    r = par.add_run()
    for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if typ:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), typ)
        else:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = txt
        r._r.append(e)
    return r


def vers_docx(doc):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    def rgb(h):
        return RGBColor.from_string(h)

    D = Document()
    sec = D.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin, sec.bottom_margin = Cm(2.3), Cm(2.0)
    sec.different_first_page_header_footer = True
    st = D.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.line_spacing = 1.15
    for nom, taille, couleur in (("Heading 1", 17, MARINE), ("Heading 2", 12.5, BLEU)):
        h = D.styles[nom]
        h.font.name, h.font.size, h.font.bold = "Georgia", Pt(taille), True
        h.font.color.rgb = rgb(couleur)
        h.paragraph_format.space_before, h.paragraph_format.space_after = Pt(16 if nom == "Heading 1" else 10), Pt(6)
        h.paragraph_format.keep_with_next = True
        rpr = h.element.get_or_add_rPr()
        rf = rpr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}rFonts")
        if rf is not None:
            for k in ("ascii", "hAnsi", "cs", "eastAsia"):
                rf.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}" + k, "Georgia")
    # en-tête / pied de page (pages suivantes)
    hp = sec.header.paragraphs[0]
    r = hp.add_run(f"{MARQUE}   |   {doc['type']}   |   {doc['societe']}")
    r.font.size, r.font.color.rgb = Pt(8), rgb(GRIS)
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = fp.add_run(f"{MARQUE}  ·  {aujourd_hui()}  ·  page ")
    r.font.size, r.font.color.rgb = Pt(8), rgb(GRIS)
    pr = _champ_page(fp)
    pr.font.size, pr.font.color.rgb = Pt(8), rgb(GRIS)

    # page de couverture : bandeau marine
    t = D.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.cell(0, 0)
    _ombre(c, MARINE)
    c.width = Cm(16.6)
    p = c.paragraphs[0]
    p.paragraph_format.space_before = Pt(60)
    r = p.add_run(MARQUE)
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "Georgia", Pt(30), True, rgb("FFFFFF")
    p2 = c.add_paragraph()
    r = p2.add_run(SLOGAN)
    r.font.size, r.font.italic, r.font.color.rgb = Pt(10.5), True, rgb("D8C8A6")
    p2.paragraph_format.space_after = Pt(150)
    p3 = c.add_paragraph()
    r = p3.add_run(doc["type"].upper())
    r.font.size, r.font.bold, r.font.color.rgb = Pt(10), True, rgb("D8C8A6")
    p4 = c.add_paragraph()
    r = p4.add_run(doc["titre"])
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "Georgia", Pt(26), True, rgb("FFFFFF")
    p5 = c.add_paragraph()
    r = p5.add_run(doc["sous_titre"])
    r.font.size, r.font.color.rgb = Pt(12), rgb("E8E4DA")
    p5.paragraph_format.space_after = Pt(70)
    p6 = c.add_paragraph()
    r = p6.add_run(f"{doc['societe']}   ·   {aujourd_hui()}")
    r.font.size, r.font.color.rgb = Pt(10), rgb("D8C8A6")
    p6.paragraph_format.space_after = Pt(40)
    D.add_page_break()

    for b in doc["blocs"]:
        k = b[0]
        if k == "h1":
            D.add_heading(b[1], level=1)
        elif k == "h2":
            D.add_heading(b[1], level=2)
        elif k == "p":
            if b[1]:
                D.add_paragraph(b[1])
        elif k == "puces":
            for x in b[1]:
                p = D.add_paragraph(x, style="List Bullet")
                p.paragraph_format.space_after = Pt(2)
        elif k == "encadre":
            t = D.add_table(rows=1, cols=1)
            c = t.cell(0, 0)
            _ombre(c, SABLE)
            p = c.paragraphs[0]
            r = p.add_run(b[1])
            r.font.name, r.font.bold, r.font.size, r.font.color.rgb = "Georgia", True, Pt(12), rgb(TONS[b[3]])
            p2 = c.add_paragraph(b[2])
            p2.paragraph_format.space_after = Pt(4)
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn
            tcPr = c._tc.get_or_add_tcPr()
            bd = OxmlElement("w:tcBorders")
            e = OxmlElement("w:left")
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "36")
            e.set(qn("w:color"), TONS[b[3]])
            bd.append(e)
            tcPr.append(bd)
            D.add_paragraph().paragraph_format.space_after = Pt(2)
        elif k == "kv":
            t = D.add_table(rows=0, cols=2)
            _bordures(t)
            for i, (a_, v) in enumerate(b[1]):
                row = t.add_row().cells
                row[0].width, row[1].width = Cm(6.2), Cm(10.4)
                row[0].paragraphs[0].add_run(str(a_)).font.color.rgb = rgb(GRIS)
                rr = row[1].paragraphs[0].add_run(str(v))
                rr.font.bold = True
                if i % 2 == 0:
                    _ombre(row[0], SABLE)
                    _ombre(row[1], SABLE)
                for cc in row:
                    cc.paragraphs[0].paragraph_format.space_after = Pt(1)
            D.add_paragraph().paragraph_format.space_after = Pt(2)
        elif k == "tableau":
            df = b[1]
            n = len(df.columns)
            t = D.add_table(rows=1, cols=n)
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            _bordures(t)
            taille = Pt(9 if n <= 4 else 7.5 if n <= 6 else 7)
            for j, col in enumerate(df.columns):
                c = t.rows[0].cells[j]
                _ombre(c, MARINE)
                r = c.paragraphs[0].add_run(str(col))
                r.font.bold, r.font.size, r.font.color.rgb = True, taille, rgb("FFFFFF")
            for i, (_, row) in enumerate(df.iterrows()):
                cells = t.add_row().cells
                for j, v in enumerate(row):
                    r = cells[j].paragraphs[0].add_run("" if pd.isna(v) else str(v))
                    r.font.size = taille
                    cells[j].paragraphs[0].paragraph_format.space_after = Pt(1)
                    if i % 2 == 1:
                        _ombre(cells[j], SABLE)
            D.add_paragraph().paragraph_format.space_after = Pt(2)
        elif k == "image":
            D.add_picture(BytesIO(b[1]), width=Cm(15.5))
            D.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif k == "saut":
            D.add_page_break()
    out = BytesIO()
    D.save(out)
    return out.getvalue()


# ------------------------------------------------------------------ rendu PDF
_SUB = {"≥": ">=", "≤": "<=", "→": "->", "−": "-", "…": "...", " ": " ", " ": " ", "’": "'", "‘": "'", "∑": "somme", "Σ": "Somme", "×": "x", "÷": "/",
        "·": "-", "≠": "<>", "≈": "~"}


def _t(s):
    s = str(s)
    for a, b in _SUB.items():
        s = s.replace(a, b)
    s = s.encode("cp1252", errors="ignore").decode("cp1252")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def vers_pdf(doc):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table,
                                    TableStyle)

    def C(h):
        return colors.HexColor("#" + h)

    W, H = A4
    marge = 2.0 * cm
    larg = W - 2 * marge
    s_p = ParagraphStyle("p", fontName="Helvetica", fontSize=9.6, leading=14, textColor=C("1B2430"), spaceAfter=6, alignment=TA_LEFT)
    s_h1 = ParagraphStyle("h1", fontName="Times-Bold", fontSize=17, leading=21, textColor=C(MARINE), spaceBefore=14, spaceAfter=8)
    s_h2 = ParagraphStyle("h2", fontName="Times-Bold", fontSize=12.5, leading=16, textColor=C(BLEU), spaceBefore=8, spaceAfter=5)
    s_c = ParagraphStyle("c", fontName="Helvetica", fontSize=7.6, leading=9.6, textColor=C("1B2430"))
    s_ch = ParagraphStyle("ch", fontName="Helvetica-Bold", fontSize=7.6, leading=9.6, textColor=colors.white)
    s_b = ParagraphStyle("b", parent=s_p, leftIndent=12, bulletIndent=2, spaceAfter=2)

    def couverture(c, d_):
        c.saveState()
        c.setFillColor(C(MARINE))
        c.rect(0, 0, W, H, fill=1, stroke=0)
        c.setFillColor(C(BEIGE))
        c.rect(marge, H - 5.6 * cm, 2.2 * cm, 0.12 * cm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Times-Bold", 32)
        c.drawString(marge, H - 4.6 * cm, MARQUE)
        c.setFillColor(C("D8C8A6"))
        c.setFont("Helvetica-Oblique", 10.5)
        c.drawString(marge, H - 6.5 * cm, _t(SLOGAN).replace("&amp;", "&"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(marge, H * 0.52, _t(doc["type"]).upper().replace("&amp;", "&"))
        c.setFillColor(colors.white)
        c.setFont("Times-Bold", 26)
        y = H * 0.52 - 1.2 * cm
        mots, ligne = _t(doc["titre"]).replace("&amp;", "&").split(), ""
        for m in mots:
            if c.stringWidth(ligne + " " + m, "Times-Bold", 26) > larg:
                c.drawString(marge, y, ligne.strip())
                y -= 1.1 * cm
                ligne = m
            else:
                ligne += " " + m
        c.drawString(marge, y, ligne.strip())
        c.setFont("Helvetica", 12)
        c.setFillColor(C("E8E4DA"))
        c.drawString(marge, y - 1.2 * cm, _t(doc["sous_titre"])[:95].replace("&amp;", "&"))
        c.setFillColor(C("D8C8A6"))
        c.setFont("Helvetica", 10)
        c.drawString(marge, 2.5 * cm, f"{_t(doc['societe'])}   -   {aujourd_hui()}".replace("&amp;", "&"))
        c.restoreState()

    def pages(c, d_):
        c.saveState()
        c.setFont("Helvetica", 7.6)
        c.setFillColor(C(GRIS))
        c.drawString(marge, H - 1.3 * cm, f"{MARQUE}   |   {_t(doc['type'])}   |   {_t(doc['societe'])}".replace("&amp;", "&"))
        c.setStrokeColor(C("D9D2BF"))
        c.line(marge, H - 1.5 * cm, W - marge, H - 1.5 * cm)
        c.line(marge, 1.5 * cm, W - marge, 1.5 * cm)
        c.drawRightString(W - marge, 1.0 * cm, f"{MARQUE}  -  {aujourd_hui()}  -  page {d_.page}")
        c.restoreState()

    out = BytesIO()
    pdf = BaseDocTemplate(out, pagesize=A4, leftMargin=marge, rightMargin=marge, topMargin=2.0 * cm, bottomMargin=2.0 * cm,
                          title=_t(doc["titre"]).replace("&amp;", "&"), author=MARQUE)
    cadre = Frame(marge, 2.0 * cm, larg, H - 4.0 * cm, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    pdf.addPageTemplates([PageTemplate(id="cover", frames=[Frame(0, 0, W, H, id="fc")], onPage=couverture, autoNextPageTemplate="corps"),
                          PageTemplate(id="corps", frames=[cadre], onPage=pages)])
    S = [Spacer(1, 1), PageBreak()]

    def tableau(df):
        n = len(df.columns)
        lon = [max(len(str(c)), df[c].astype(str).map(len).quantile(0.9) if len(df) else 4) for c in df.columns]
        lon = [min(max(l, 9), 38) for l in lon]
        tot = sum(lon)
        cw = [larg * l / tot for l in lon]
        data = [[Paragraph(_t(c), s_ch) for c in df.columns]]
        for _, r in df.iterrows():
            data.append([Paragraph(_t("" if pd.isna(v) else v), s_c) for v in r])
        t = Table(data, colWidths=cw, repeatRows=1)
        ts = [("BACKGROUND", (0, 0), (-1, 0), C(MARINE)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("LINEBELOW", (0, 0), (-1, -1), 0.3, C("D9D2BF")), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
              ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        for i in range(2, len(data), 2):
            ts.append(("BACKGROUND", (0, i), (-1, i), C(SABLE)))
        t.setStyle(TableStyle(ts))
        return t

    for b in doc["blocs"]:
        k = b[0]
        if k == "h1":
            S.append(Paragraph(_t(b[1]), s_h1))
        elif k == "h2":
            S.append(Paragraph(_t(b[1]), s_h2))
        elif k == "p":
            if b[1]:
                S.append(Paragraph(_t(b[1]), s_p))
        elif k == "puces":
            for x in b[1]:
                S.append(Paragraph(_t(x), s_b, bulletText="•"))
            S.append(Spacer(1, 4))
        elif k == "encadre":
            ton = TONS[b[3]]
            inner = [Paragraph(f'<font name="Times-Bold" size="12" color="#{ton}">{_t(b[1])}</font>', s_p), Paragraph(_t(b[2]), s_p)]
            t = Table([[inner]], colWidths=[larg])
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), C(SABLE)), ("LINEBEFORE", (0, 0), (0, -1), 3.5, C(ton)),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
            S += [KeepTogether(t), Spacer(1, 8)]
        elif k == "kv":
            data = [[Paragraph(_t(a_), s_c), Paragraph(f"<b>{_t(v)}</b>", s_c)] for a_, v in b[1]]
            t = Table(data, colWidths=[larg * 0.4, larg * 0.6])
            ts = [("LINEBELOW", (0, 0), (-1, -1), 0.3, C("D9D2BF")), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
            for i in range(0, len(data), 2):
                ts.append(("BACKGROUND", (0, i), (-1, i), C(SABLE)))
            t.setStyle(TableStyle(ts))
            S += [t, Spacer(1, 8)]
        elif k == "tableau":
            S += [tableau(b[1]), Spacer(1, 8)]
        elif k == "image":
            from PIL import Image as PI
            im = PI.open(BytesIO(b[1]))
            w = larg * 0.92
            S += [Image(BytesIO(b[1]), width=w, height=w * im.height / im.width), Spacer(1, 6)]
        elif k == "saut":
            S.append(PageBreak())
    pdf.build(S)
    return out.getvalue()
