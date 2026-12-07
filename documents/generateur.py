from io import BytesIO
from datetime import date
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from modules.reglementation import TEXTES
from documents.avis import calculer as calculer_avis

def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def _periodicite(f):
    return {1: "annuellement", 2: "semestriellement", 4: "trimestriellement"}[f]


def _nouveau_doc():
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2.2)
    return doc


def _tableau(doc, entetes, lignes):
    t = doc.add_table(rows=1, cols=len(entetes))
    t.style = "Light Grid Accent 1"
    for i, e in enumerate(entetes):
        t.rows[0].cells[i].text = str(e)
    for ligne in lignes:
        cells = t.add_row().cells
        for i, v in enumerate(ligne):
            cells[i].text = str(v)
    return t


def _octets(doc):
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _chiffres_cles(d):
    return [
        ("Montant de l'émission", f"{fmt(d['N'], 0)} MAD"),
        ("Nombre de titres", fmt(d["N"] / d["vn"], 0)),
        ("Valeur nominale", f"{fmt(d['vn'], 0)} MAD"),
        ("Durée", f"{d['n']} ans"),
        ("Taux facial", f"{fmt(d['c'] * 100)} %"),
        ("Rendement actuariel (investisseur)", f"{fmt(d['tra'] * 100, 3)} %"),
        ("Coût effectif (émetteur)", f"{fmt(d['tre'] * 100, 3)} %"),
        ("Duration", f"{fmt(d['dur'])} ans"),
    ]

def _cadre(doc, operation, numero):
    doc.add_heading(f"{numero}. Cadre réglementaire", level=1)
    for titre, objet in TEXTES[operation]:
        doc.add_paragraph(f"{titre} : {objet}", style="List Bullet")
def _section_avis(doc, operation, d, numero):
    a = calculer_avis(operation, d)
    doc.add_heading(f"{numero}. Analyse, avis et recommandation", level=1)
    p = doc.add_paragraph()
    p.add_run(f"Avis : {a['verdict']}").bold = True
    doc.add_paragraph(a["synthese"])
    for titre, liste in (("Points favorables", a["forces"]), ("Points de vigilance", a["vigilances"])):
        if liste:
            doc.add_paragraph().add_run(titre).bold = True
            for t in liste:
                doc.add_paragraph(t, style="List Bullet")
    doc.add_paragraph().add_run("Recommandation").bold = True
    doc.add_paragraph(a["recommandation"])
    if a["recos"]:
        doc.add_paragraph().add_run("Conditions et ajustements proposés").bold = True
        for t in a["recos"]:
            doc.add_paragraph(t, style="List Bullet")
def communique_obligataire(d):
    doc = _nouveau_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run(f"Communiqué de presse | {date.today().strftime('%d/%m/%Y')}").italic = True

    doc.add_heading(f"{d['emetteur']} lance un emprunt obligataire de {fmt(d['N'], 0)} MAD", level=1)

    doc.add_paragraph(
        f"{d['emetteur']} annonce le lancement d'un emprunt obligataire d'un montant de "
        f"{fmt(d['N'], 0)} MAD, représenté par {fmt(d['N'] / d['vn'], 0)} titres d'une valeur nominale de "
        f"{fmt(d['vn'], 0)} MAD, d'une durée de {d['n']} ans. Les titres sont émis à "
        f"{fmt(d['pe'] * 100)} % du nominal et portent un coupon de {fmt(d['c'] * 100)} % versé "
        f"{_periodicite(d['f'])}. Le remboursement s'effectue selon le mode « {d['mode'].lower()} »."
    )
    doc.add_paragraph(
        f"Le rendement actuariel offert aux souscripteurs ressort à {fmt(d['tra'] * 100, 3)} %. "
        f"Pour l'émetteur, le coût effectif de cette ressource, frais d'émission inclus, s'élève à "
        f"{fmt(d['tre'] * 100, 3)} %."
    )

    doc.add_heading("Chiffres clés", level=2)
    _tableau(doc, ["Indicateur", "Valeur"], _chiffres_cles(d))

    doc.add_paragraph()
    a = doc.add_paragraph(
        "Ce document est un projet généré automatiquement à des fins pédagogiques. Les données "
        "doivent être validées avant toute utilisation."
    )
    a.runs[0].italic = True
    a.runs[0].font.size = Pt(9)
    return _octets(doc)


def note_obligataire(d):
    doc = _nouveau_doc()
    doc.add_heading(f"Note d'information : emprunt obligataire {d['emetteur']}", level=0)
    doc.add_paragraph(f"Établie le {date.today().strftime('%d/%m/%Y')}")

    doc.add_heading("1. Cadre et objet de l'opération", level=1)
    doc.add_paragraph(
        f"La présente note analyse l'émission d'un emprunt obligataire par {d['emetteur']} pour un "
        f"montant de {fmt(d['N'], 0)} MAD. Elle présente les caractéristiques des titres, le "
        f"rendement offert aux investisseurs, le coût de la ressource pour l'émetteur et la "
        f"sensibilité des titres aux variations de taux."
    )

    doc.add_heading("2. Caractéristiques des titres", level=1)
    _tableau(doc, ["Caractéristique", "Valeur"], [
        ("Émetteur", d["emetteur"]),
        ("Montant de l'émission", f"{fmt(d['N'], 0)} MAD"),
        ("Valeur nominale", f"{fmt(d['vn'], 0)} MAD"),
        ("Nombre de titres", fmt(d["N"] / d["vn"], 0)),
        ("Prix d'émission", f"{fmt(d['pe'] * 100)} % du nominal"),
        ("Taux facial", f"{fmt(d['c'] * 100)} %"),
        ("Périodicité des coupons", _periodicite(d["f"])),
        ("Durée", f"{d['n']} ans"),
        ("Mode d'amortissement", d["mode"]),
        ("Prime de remboursement", f"{fmt(d['prime'] * 100)} %"),
        ("Frais d'émission", f"{fmt(d['frais'] * 100)} % du montant"),
    ])

    doc.add_heading("3. Analyse financière", level=1)
    doc.add_paragraph(
        f"Le rendement actuariel brut pour le souscripteur est de {fmt(d['tra'] * 100, 3)} %. "
        f"Pour l'émetteur, la prise en compte du prix d'émission et des frais conduit à un coût "
        f"effectif de {fmt(d['tre'] * 100, 3)} %, à comparer au taux facial de {fmt(d['c'] * 100)} %. "
        f"Le total des intérêts versés sur la durée de vie de l'emprunt s'élève à "
        f"{fmt(d['interets'], 0)} MAD."
    )

    doc.add_heading("4. Risque de taux", level=1)
    doc.add_paragraph(
        f"Au taux de marché de {fmt(d['y'] * 100)} %, la valeur du titre est de {fmt(d['vp_pct'])} % du "
        f"nominal. La duration de Macaulay est de {fmt(d['dur'])} ans, la sensibilité de "
        f"{fmt(d['dm'])} et la convexité de {fmt(d['conv'])}. Le tableau suivant présente l'effet "
        f"de variations du taux de marché."
    )
    _tableau(doc, list(d["scen"].columns), d["scen"].values.tolist())

    doc.add_heading("5. Tableau d'amortissement", level=1)
    _tableau(doc, list(d["echeancier"].columns), d["echeancier"].values.tolist())
    _section_avis(doc, "emprunt", d, 7)
    _cadre(doc, "emprunt", 8)
    doc.add_heading("7. Avertissement", level=1)
    doc.add_paragraph(
        "Document généré automatiquement à des fins pédagogiques. Il ne constitue ni une offre "
        "au public ni un document visé par l'autorité de marché. Les données utilisées doivent "
        "être vérifiées avant toute diffusion."
    )
    return _octets(doc)
def communique_augmentation(d):
    doc = _nouveau_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run(f"Communiqué de presse | {date.today().strftime('%d/%m/%Y')}").italic = True

    doc.add_heading(f"{d['emetteur']} lance une augmentation de capital de {fmt(d['montant'], 0)} MAD", level=1)
    doc.add_paragraph(
        f"{d['emetteur']} annonce une augmentation de capital en numéraire avec maintien du droit "
        f"préférentiel de souscription, par l'émission de {fmt(d['n'], 0)} actions nouvelles de "
        f"{fmt(d['vn'], 0)} MAD de valeur nominale, au prix unitaire de {fmt(d['Pe'])} MAD. "
        f"Les actionnaires pourront souscrire à raison de {d['parite']}."
    )
    doc.add_paragraph(
        f"Le prix d'émission fait ressortir une décote de {fmt(d['decote'] * 100)} % par rapport au "
        f"cours de référence de {fmt(d['P0'])} MAD. La valeur théorique du droit préférentiel de "
        f"souscription ressort à {fmt(d['dps'])} MAD et le cours théorique après détachement à "
        f"{fmt(d['prix_ex'])} MAD."
    )
    doc.add_heading("Chiffres clés", level=2)
    _tableau(doc, ["Indicateur", "Valeur"], [
        ("Montant de l'opération", f"{fmt(d['montant'], 0)} MAD"),
        ("Actions nouvelles", fmt(d["n"], 0)),
        ("Prix d'émission", f"{fmt(d['Pe'])} MAD"),
        ("Parité", d["parite"]),
        ("Décote d'émission", f"{fmt(d['decote'] * 100)} %"),
        ("Valeur théorique du DPS", f"{fmt(d['dps'])} MAD"),
        ("Dilution", f"{fmt(d['dilution'] * 100)} %"),
    ])
    doc.add_paragraph()
    a = doc.add_paragraph("Projet généré automatiquement à des fins pédagogiques. Données à valider avant toute utilisation.")
    a.runs[0].italic = True
    a.runs[0].font.size = Pt(9)
    return _octets(doc)


def note_augmentation(d):
    doc = _nouveau_doc()
    doc.add_heading(f"Note d'opération : augmentation de capital {d['emetteur']}", level=0)
    doc.add_paragraph(f"Établie le {date.today().strftime('%d/%m/%Y')}")

    doc.add_heading("1. Cadre et objet de l'opération", level=1)
    doc.add_paragraph(
        f"La présente note analyse l'augmentation de capital en numéraire de {d['emetteur']}, avec "
        f"maintien du droit préférentiel de souscription, pour un montant de {fmt(d['montant'], 0)} MAD. "
        f"Elle présente les caractéristiques de l'opération, son prix, son effet de dilution et son "
        f"impact sur la situation financière de la société et de l'actionnaire."
    )

    doc.add_heading("2. Caractéristiques de l'opération", level=1)
    _tableau(doc, ["Caractéristique", "Valeur"], [
        ("Émetteur", d["emetteur"]),
        ("Actions nouvelles", fmt(d["n"], 0)),
        ("Valeur nominale", f"{fmt(d['vn'])} MAD"),
        ("Prix d'émission", f"{fmt(d['Pe'])} MAD"),
        ("Prime d'émission par action", f"{fmt(d['Pe'] - d['vn'])} MAD"),
        ("Parité de souscription", d["parite"]),
        ("Montant levé", f"{fmt(d['montant'], 0)} MAD"),
        ("Dont augmentation du capital social", f"{fmt(d['aug_nominale'], 0)} MAD"),
        ("Dont prime d'émission", f"{fmt(d['prime'], 0)} MAD"),
    ])

    doc.add_heading("3. Analyse du prix et du droit préférentiel", level=1)
    doc.add_paragraph(
        f"Le prix d'émission de {fmt(d['Pe'])} MAD est inférieur de {fmt(d['decote'] * 100)} % au cours "
        f"de référence de {fmt(d['P0'])} MAD. Après l'opération, le cours théorique ex-droit s'établit à "
        f"{fmt(d['prix_ex'])} MAD. La différence, soit {fmt(d['dps'])} MAD, mesure la valeur théorique du "
        f"droit préférentiel de souscription, que l'actionnaire peut céder s'il ne souscrit pas."
    )

    doc.add_heading("4. Impact sur la société", level=1)
    doc.add_paragraph(
        f"Le nombre d'actions augmente et les actionnaires qui ne souscrivent pas subissent une dilution "
        f"de {fmt(d['dilution'] * 100)} %. Le tableau suivant compare la situation avant et après "
        f"l'opération."
    )
    _tableau(doc, list(d["tableau"].columns), d["tableau"].values.tolist())

    if d["compare"] is not None:
        doc.add_heading("5. Situation d'un actionnaire", level=1)
        _tableau(doc, list(d["compare"].columns), d["compare"].values.tolist())
    _section_avis(doc, "augmentation", d, 6)
    _cadre(doc, "augmentation", 7)
    doc.add_heading("8. Avertissement", level=1)
    doc.add_paragraph(
        "Document généré automatiquement à des fins pédagogiques. Il ne remplace pas le prospectus "
        "visé par l'autorité de marché. Les données doivent être vérifiées avant toute diffusion."
    )
    return _octets(doc)

def communique_ipo(d):
    doc = _nouveau_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run(f"Communiqué de presse | {date.today().strftime('%d/%m/%Y')}").italic = True
    doc.add_heading(f"{d['emetteur']} annonce son introduction en Bourse", level=1)
    doc.add_paragraph(
        f"{d['emetteur']} annonce le lancement de son introduction en Bourse, par une offre de "
        f"{fmt(d['X'], 0)} actions au prix de {fmt(d['prix'])} MAD par action, soit un produit brut de "
        f"{fmt(d['brut'], 0)} MAD. L'offre comprend {fmt(d['n_new'], 0)} actions nouvelles et "
        f"{fmt(d['n_cess'], 0)} actions cédées, et porte le flottant à {fmt(d['flottant'] * 100)} % du capital."
    )
    doc.add_paragraph(
        f"Le prix d'offre fait ressortir une décote d'introduction de {fmt(d['decote'] * 100)} % par rapport "
        f"à la valeur de référence de {fmt(d['p_ref'])} MAD par action. La capitalisation après opération "
        f"ressort à {fmt(d['cap_post'], 0)} MAD."
    )
    doc.add_heading("Chiffres clés", level=2)
    _tableau(doc, ["Indicateur", "Valeur"], [
        ("Prix d'offre", f"{fmt(d['prix'])} MAD"),
        ("Actions offertes", fmt(d["X"], 0)),
        ("Flottant", f"{fmt(d['flottant'] * 100)} %"),
        ("Produit brut de l'offre", f"{fmt(d['brut'], 0)} MAD"),
        ("Produit net pour la société", f"{fmt(d['net'], 0)} MAD"),
        ("Capitalisation après opération", f"{fmt(d['cap_post'], 0)} MAD"),
        ("PER implicite", fmt(d["per_impl"])),
    ])
    doc.add_paragraph()
    a = doc.add_paragraph("Projet généré automatiquement à des fins pédagogiques. Données à valider avant toute utilisation.")
    a.runs[0].italic = True
    a.runs[0].font.size = Pt(9)
    return _octets(doc)


def note_ipo(d):
    doc = _nouveau_doc()
    doc.add_heading(f"Note d'opération : introduction en Bourse de {d['emetteur']}", level=0)
    doc.add_paragraph(f"Établie le {date.today().strftime('%d/%m/%Y')}")

    doc.add_heading("1. Cadre et objet de l'opération", level=1)
    doc.add_paragraph(
        f"La présente note analyse l'introduction en Bourse de {d['emetteur']} : valorisation, prix de "
        f"l'offre, structure de l'offre, produit attendu et effet sur la situation financière de la société."
    )
    doc.add_heading("2. Valorisation", level=1)
    lignes = [(k, f"{fmt(v, 0)} MAD") for k, v in d["vals"].items()]
    lignes.append(("Valeur de référence retenue (moyenne)", f"{fmt(d['v_ref'], 0)} MAD"))
    lignes.append(("Valeur de référence par action", f"{fmt(d['p_ref'])} MAD"))
    _tableau(doc, ["Méthode", "Valeur des capitaux propres"], lignes)
    doc.add_paragraph(
        f"Une décote d'introduction de {fmt(d['decote'] * 100)} % est appliquée, ce qui fixe le prix d'offre à "
        f"{fmt(d['prix'])} MAD par action. Le PER implicite ressort à {fmt(d['per_impl'])}."
    )
    doc.add_heading("3. Caractéristiques de l'offre", level=1)
    _tableau(doc, ["Caractéristique", "Valeur"], [
        ("Actions nouvelles", fmt(d["n_new"], 0)),
        ("Actions cédées par les actionnaires actuels", fmt(d["n_cess"], 0)),
        ("Total des actions offertes", fmt(d["X"], 0)),
        ("Flottant après opération", f"{fmt(d['flottant'] * 100)} %"),
        ("Produit brut de l'offre", f"{fmt(d['brut'], 0)} MAD"),
        ("Frais d'introduction", f"{fmt(d['frais_mad'], 0)} MAD"),
        ("Produit net pour la société", f"{fmt(d['net'], 0)} MAD"),
    ])
    doc.add_heading("4. Impact sur la société", level=1)
    _tableau(doc, list(d["tableau"].columns), d["tableau"].values.tolist())
    _section_avis(doc, "ipo", d, 5)
    _cadre(doc, "ipo", 6)
    doc.add_heading("7. Avertissement", level=1)
    doc.add_paragraph(
        "Document généré automatiquement à des fins pédagogiques. Il ne remplace pas le prospectus "
        "visé par l'autorité de marché. Les données doivent être vérifiées avant toute diffusion."
    )
    return _octets(doc)

def communique_fa(d):
    doc = _nouveau_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.add_run(f"Communiqué de presse | {date.today().strftime('%d/%m/%Y')}").italic = True
    doc.add_heading(f"{d['acq']} annonce l'acquisition de {fmt(d['pct'] * 100, 0)} % de {d['cible']}", level=1)
    doc.add_paragraph(
        f"{d['acq']} annonce l'acquisition de {fmt(d['pct'] * 100, 0)} % du capital de {d['cible']} pour un prix de "
        f"{fmt(d['prix'], 0)} MAD, soit {fmt(d['prix_action'])} MAD par action. Ce prix fait ressortir une prime de "
        f"contrôle de {fmt(d['prime'] * 100)} % sur la valeur de référence. L'opération est financée à "
        f"{fmt(d['cash'] * 100, 0)} % en numéraire et à {fmt((1 - d['cash']) * 100, 0)} % par l'émission de "
        f"{fmt(d['n_new'], 0)} actions nouvelles."
    )
    sens = "relutive" if d["relution"] >= 0 else "dilutive"
    doc.add_paragraph(
        f"L'opération est {sens} pour le bénéfice par action, qui passe de {fmt(d['bpa_av'])} MAD à "
        f"{fmt(d['bpa_pf'])} MAD ({fmt(d['relution'] * 100)} %). Elle génère un écart d'acquisition de "
        f"{fmt(d['goodwill'], 0)} MAD."
    )
    doc.add_heading("Chiffres clés", level=2)
    _tableau(doc, ["Indicateur", "Valeur"], [
        ("Prix d'acquisition", f"{fmt(d['prix'], 0)} MAD"),
        ("Prime de contrôle", f"{fmt(d['prime'] * 100)} %"),
        ("PER payé", "n.d." if d["per_paye"] is None else fmt(d["per_paye"])),
        ("Actions nouvelles émises", fmt(d["n_new"], 0)),
        ("Dette d'acquisition", f"{fmt(d['dette_new'], 0)} MAD"),
        ("BPA avant / après", f"{fmt(d['bpa_av'])} / {fmt(d['bpa_pf'])} MAD"),
        ("Écart d'acquisition", f"{fmt(d['goodwill'], 0)} MAD"),
    ])
    doc.add_paragraph()
    a = doc.add_paragraph("Projet généré automatiquement à des fins pédagogiques. Données à valider avant toute utilisation.")
    a.runs[0].italic = True
    a.runs[0].font.size = Pt(9)
    return _octets(doc)


def note_fa(d):
    doc = _nouveau_doc()
    doc.add_heading(f"Note d'opération : acquisition de {d['cible']} par {d['acq']}", level=0)
    doc.add_paragraph(f"Établie le {date.today().strftime('%d/%m/%Y')}")
    doc.add_heading("1. Cadre et objet de l'opération", level=1)
    doc.add_paragraph(
        f"La présente note analyse l'acquisition de {fmt(d['pct'] * 100, 0)} % du capital de {d['cible']} par "
        f"{d['acq']} : valorisation de la cible, prix, financement, effet sur le bénéfice par action et "
        f"situation financière du groupe."
    )
    doc.add_heading("2. Valorisation de la cible", level=1)
    lignes = [(k, f"{fmt(v, 0)} MAD") for k, v in d["vals"].items()]
    lignes += [("Valeur autonome retenue (moyenne)", f"{fmt(d['v_auto'], 0)} MAD"),
               ("Valeur avec prime de contrôle (100 %)", f"{fmt(d['v100'], 0)} MAD")]
    _tableau(doc, ["Méthode", "Valeur des capitaux propres"], lignes)
    doc.add_heading("3. Conditions financières", level=1)
    _tableau(doc, ["Élément", "Valeur"], [
        ("Prix payé", f"{fmt(d['prix'], 0)} MAD"),
        ("Prix par action de la cible", f"{fmt(d['prix_action'])} MAD"),
        ("Frais de transaction", f"{fmt(d['frais'], 0)} MAD"),
        ("Financement par dette", f"{fmt(d['dette_new'], 0)} MAD"),
        ("Financement par actions nouvelles", f"{fmt(d['eq_new'], 0)} MAD ({fmt(d['n_new'], 0)} actions)"),
        ("Parité d'échange (part payée en titres)", f"{fmt(d['parite'], 4)} action de l'acquéreur pour 1 action de la cible"),
        ("Écart d'acquisition (goodwill)", f"{fmt(d['goodwill'], 0)} MAD"),
    ])
    doc.add_heading("4. Impact sur le groupe", level=1)
    sens = "relutive" if d["relution"] >= 0 else "dilutive"
    doc.add_paragraph(
        f"L'opération est {sens} : le BPA passe de {fmt(d['bpa_av'])} MAD à {fmt(d['bpa_pf'])} MAD "
        f"({fmt(d['relution'] * 100)} %). Les synergies annuelles avant impôt nécessaires pour équilibrer le BPA "
        f"s'élèvent à {fmt(max(d['s_star'], 0), 0)} MAD."
    )
    _tableau(doc, list(d["tableau"].columns), d["tableau"].values.tolist())
    _section_avis(doc, "fa", d, 5)
    _cadre(doc, "fa", 6)
    doc.add_heading("7. Avertissement", level=1)
    doc.add_paragraph(
        "Document généré automatiquement à des fins pédagogiques. Il ne remplace pas les documents "
        "d'information visés par l'autorité de marché. Les données doivent être vérifiées avant toute diffusion."
    )
    return _octets(doc)