"""Lecteur universel : PDF, Word, Excel (et CSV / TXT).

Deux usages :
  - lire_etats(...)      : retrouve bilan et CPC (états de synthèse) dans n'importe quel document ;
  - lire_operation(...)  : retrouve les caractéristiques d'une opération déjà rédigée
                           (note d'opération, prospectus, communiqué).
Toutes les valeurs extraites sont accompagnées de leur source (ligne du document),
afin que l'utilisateur puisse vérifier ce qui a été lu.
"""
import re
import unicodedata
from io import BytesIO

import pandas as pd

EXTENSIONS = ("pdf", "docx", "doc", "xlsx", "xlsm", "xls", "csv", "txt")

# ------------------------------------------------------------------ outils
def _nom(f):
    return getattr(f, "name", str(f))


def _octets(f):
    if hasattr(f, "getvalue"):
        return f.getvalue()
    if hasattr(f, "read"):
        return f.read()
    with open(f, "rb") as h:
        return h.read()


def sans_accent(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn").lower()


def _compacter(s):
    """Réunit les lettres espacées (« N O T E ») et normalise les espaces."""
    s = re.sub(r"(?<=\b\w) (?=\w\b)", "", s)
    return re.sub(r"[ \t  ]+", " ", s)


_NOMBRE = re.compile(r"\(?-?\s?\d{1,3}(?:[   .]\d{3})+(?:,\d+)?\)?|\(?-?\d+(?:[,.]\d+)?\)?")


def parse_nombre(s):
    """'1 234 567,89' / '(1.234)' / '5 000.000.000' -> float."""
    s = str(s).strip()
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-")
    s = s.strip("()- ").replace(" ", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(?:[ .]\d{3})+(?:,\d+)?", s):
        s = s.replace(" ", "").replace(".", "")
    s = s.replace(" ", "").replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def _scinder(raw):
    """Une suite de groupes de chiffres ('100 000 100 000', '92 965 023 711 192 319 704 719') peut être un seul grand
    nombre ou plusieurs colonnes. On retient le découpage dont les nombres ont des ordres de grandeur voisins ;
    à défaut, la suite est un seul nombre."""
    import math
    g = re.split(r"[ \u00a0\u202f]", raw.strip())
    n = len(g)
    if n < 4 or not all(x.isdigit() for x in g):
        return [parse_nombre(raw)]
    meilleur = None
    for masque in range(1, 2 ** (n - 1)):
        coupes = [0] + [i + 1 for i in range(n - 1) if masque >> i & 1] + [n]
        parts = [g[coupes[j]:coupes[j + 1]] for j in range(len(coupes) - 1)]
        if any(len(p) < 2 for p in parts) or any(p[0].startswith("0") for p in parts[1:]):
            continue
        vals = [float("".join(p)) for p in parts]
        if any(v <= 0 for v in vals):
            continue
        logs = [abs(math.log(vals[j + 1] / vals[j])) for j in range(len(vals) - 1)]
        if max(logs) > 3.4:
            continue
        cout = sum(logs) / len(logs)
        cle = (round(cout, 6), len(vals))
        if meilleur is None or cle < meilleur[0]:
            meilleur = (cle, vals)
    if meilleur and meilleur[0][0] <= 1.1:
        return meilleur[1]
    return [parse_nombre(raw)]


def nombres(ligne):
    out = []
    ms = list(_NOMBRE.finditer(ligne))
    seuil = 6 if len(ms) > 1 else 4  # plusieurs nombres déjà séparés : un groupe de 4 est un seul nombre
    for m in ms:
        raw = m.group()
        groupes = len(re.split(r"[ \u00a0\u202f]", raw.strip()))
        if re.fullmatch(r"\d{1,3}(?:[ \u00a0\u202f]\d{3}){3,}", raw.strip()) and groupes >= seuil:
            out += [v for v in _scinder(raw) if v is not None]
            continue
        v = parse_nombre(raw)
        if v is not None:
            out.append(v)
    return out


# ------------------------------------------------------------------ lecture brute
def lire_brut(fichier):
    """Retourne (texte, lignes). Chaque ligne est une chaîne ; les tableaux sont aplatis en lignes 'a | b | c'."""
    nom, data = _nom(fichier), _octets(fichier)
    ext = nom.lower().rsplit(".", 1)[-1] if "." in nom else ""
    lignes = []
    if ext == "pdf":
        try:
            import pdfplumber
            with pdfplumber.open(BytesIO(data)) as pdf:
                for p in pdf.pages:
                    lignes += (p.extract_text() or "").split("\n")
        except Exception:
            from pypdf import PdfReader
            for p in PdfReader(BytesIO(data)).pages:
                lignes += (p.extract_text() or "").split("\n")
    elif ext in ("docx", "doc"):
        import docx
        d = docx.Document(BytesIO(data))
        corps = d.element.body
        for el in corps.iterchildren():
            if el.tag.endswith("}p"):
                lignes.append("".join(t.text or "" for t in el.iter() if t.tag.endswith("}t")))
            elif el.tag.endswith("}tbl"):
                for tr in el.iter():
                    if tr.tag.endswith("}tr"):
                        cells = []
                        for tc in tr:
                            if tc.tag.endswith("}tc"):
                                cells.append(" ".join("".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
                                                      for p in tc if p.tag.endswith("}p")).strip())
                        lignes.append(" | ".join(cells))
    elif ext in ("xlsx", "xlsm", "xls"):
        import openpyxl
        wb = openpyxl.load_workbook(BytesIO(data), data_only=True)
        for ws in wb:
            lignes.append(f"## FEUILLE {ws.title}")
            for row in ws.iter_rows(values_only=True):
                cells = ["" if c is None else (str(int(c)) if isinstance(c, float) and c == int(c) else str(c)) for c in row]
                if any(cells):
                    lignes.append(" | ".join(cells))
    elif ext in ("csv", "txt"):
        lignes = data.decode("utf-8", errors="ignore").split("\n")
    else:
        raise ValueError(f"Format non pris en charge : .{ext}. Formats acceptés : PDF, Word, Excel, CSV, TXT.")
    lignes = [_compacter(l).strip() for l in lignes]
    lignes = [l for l in lignes if l]
    return "\n".join(lignes), lignes


# ------------------------------------------------------------------ classification
def classer_document(texte):
    t = sans_accent(texte)
    pts_etats = sum(k in t for k in ("total actif", "total passif", "capitaux propres", "resultat net", "resultat d'exploitation",
                                    "dettes de financement", "capital social"))
    pts_note = sum(k in t for k in ("note d'operation", "prospectus", "visa de l'ammc", "periode de souscription",
                                   "date de jouissance", "valeur nominale unitaire", "communique de presse"))
    return dict(etats=pts_etats >= 3, operation=pts_note >= 2, pts_etats=pts_etats, pts_note=pts_note)


# ------------------------------------------------------------------ états de synthèse
# clé : (motifs sur la ligne normalisée sans accent, ...)  -> premier motif qui correspond
MOTIFS = {
    "total_actif": [r"^total (?:general )?(?:de l')?actif(?!s)"],
    "total_passif": [r"^total (?:general )?(?:du )?passif(?!s)"],
    "total_general": [r"^total general\b"],
    "capital": [r"^(?:[ivx]+\W+)?capital (?:social|personnel|souscrit)", r"^capital, fonds", r"^capital\b(?! (?:appele|non))"],
    "reserves": [r"^(?:[ivx]+\W+)?reserves?", r"^autres reserves", r"^report a nouveau", r"^primes? d.emission", r"^primes? liees au capital",
                 r"^part des interets ne donnant pas"],
    "rn": [r"^(?:[ivx]+\W+)?resultat net(?: de l.exercice)?(?! - part)", r"^benefice net", r"^resultat de l.exercice", r"^resutat net"],
    "cp": [r"^total (?:des )?capitaux propres", r"^capitaux propres(?: \(a\))?\b(?! assimiles)(?! - part)", r"^total capitaux propres"],
    "dettes_fin": [r"^dettes? de financement", r"^total (?:des )?dettes? de financement", r"^emprunts? obligataires?"],
    "dettes_fin_cum": [r"^emprunts? et dettes? financieres?"],
    "rex": [r"^(?:[ivx]+\W+)?resultat d.exploitation", r"^resultat operationnel(?! recurrent)"],
    "ch_fin": [r"^charges? d.interets?", r"^cout d.endettement financier brut", r"^(?:[ivx]+\W+)?charges? financieres?", r"^total charges? financieres?"],
    "dotations": [r"^dotations? d.exploitation", r"^dotations? aux amortissements", r"^amortissements et pertes de valeur"],
}
LIBELLES = {"total_actif": "Total actif", "total_passif": "Total passif", "capital": "Capital social",
            "reserves": "Réserves, primes et report à nouveau", "rn": "Résultat net de l'exercice",
            "cp": "Total capitaux propres", "dettes_fin": "Dettes de financement", "rex": "Résultat d'exploitation",
            "ch_fin": "Charges financières", "dotations": "Dotations aux amortissements"}
REQUIS = ["capital", "cp", "dettes_fin", "total_actif", "total_passif", "rn"]
CUMULATIFS = {"reserves", "dettes_fin_cum"}  # plusieurs lignes à additionner
POSITIFS = {"ch_fin", "dotations"}  # charges : valeur absolue
SOCIAL, CONSO = "Comptes sociaux (CGNC)", "Comptes consolidés (IFRS)"


def _unite(texte):
    t = sans_accent(texte)
    if re.search(r"en (?:milliers|kdh|k ?dh|kmad)|\(kdh\)|\(en k", t):
        return 1_000.0, "milliers de dirhams"
    if re.search(r"en millions|\(mdh\)|\(en m", t):
        return 1_000_000.0, "millions de dirhams"
    return 1.0, "dirhams"


def _unite_ligne(norm):
    if re.search(r"\(en milliers de dirhams\)|en milliers de dirhams|\(en kdh\)", norm):
        return 1_000.0
    if re.search(r"\(en millions de dirhams\)|en millions de dirhams|\(en mdh\)", norm):
        return 1_000_000.0
    if re.search(r"\(en dirhams\)|\(en mad\)", norm):
        return 1.0
    return None


def _extraire_cles(lignes, coef_defaut=1.0):
    """Parcourt les lignes ; retourne {section: {cle: dict(N, N1, ligne, coef)}}.
    Une section = un référentiel (comptes sociaux CGNC, comptes consolidés IFRS) ; l'unité est suivie ligne à ligne."""
    sections = {"Document": {}}
    sec, coef, ctx = "Document", coef_defaut, None
    for l in lignes:
        norm = sans_accent(l)
        if len(norm) < 90:
            if re.search(r"comptes consolides|normes ifrs", norm):
                sec = CONSO
            elif re.search(r"comptes sociaux|comptes individuels", norm):
                sec = SOCIAL
            sections.setdefault(sec, {})
            if re.search(r"bilan.{0,8}actif|^actif\b", norm):
                ctx = "actif"
            elif re.search(r"bilan.{0,8}passif|^passif\b", norm):
                ctx = "passif"
        u = _unite_ligne(norm)
        if u is not None:
            coef = u
        trouve = sections[sec]
        norm_net = re.sub(r"^[\s|\-•*]+", "", norm)
        premier = re.split(r"\s*\|\s*", norm_net)[0] if "|" in norm_net else norm_net
        for cle, motifs in MOTIFS.items():
            if cle in trouve and cle not in CUMULATIFS:
                continue
            if not any(re.search(m, premier) for m in motifs):
                continue
            reste = l.split("|", 1)[1] if "|" in l else re.sub(r"^[^\d(\-]*(?:\([a-z]\)\s*)?", "", l)
            nums = nombres(reste)
            if not nums:
                continue
            if cle in CUMULATIFS and len(nums) < 2:
                continue  # un seul nombre : on ne sait pas s'il s'agit de N ou de N-1
            N = nums[-2] if len(nums) >= 2 else nums[-1]
            N1 = nums[-1] if len(nums) >= 2 else None
            if cle in POSITIFS:
                N, N1 = abs(N), (abs(N1) if N1 is not None else None)
            k = cle
            if cle == "total_general":
                k = "total_actif" if ctx == "actif" else "total_passif" if ctx == "passif" else None
                if k is None or k in trouve:
                    continue
            if k in CUMULATIFS and k in trouve:
                trouve[k]["N"] += N
                trouve[k]["N1"] = (trouve[k]["N1"] or 0) + (N1 or 0)
                trouve[k]["ligne"] += " + " + l[:60]
            else:
                trouve[k] = dict(N=N, N1=N1, ligne=l[:140], coef=coef)
    for sec_, d in sections.items():
        if "dettes_fin" not in d and "dettes_fin_cum" in d:
            d["dettes_fin"] = d["dettes_fin_cum"]
        d.pop("dettes_fin_cum", None)
    return {k: v for k, v in sections.items() if len(v) >= 4}


def _info_depuis_texte(texte, nom_fichier, capital=None):
    info, src = {}, {}
    t = texte
    m = re.search(r"(?:raison sociale|d[ée]nomination(?: sociale)?)\s*:?\s*([A-Z][\w&\-\. ]{2,50}?(?:S\.?A\.?|SARL|SA)\b)", t)
    if not m:
        m = re.search(r"\b([A-ZÀ-Ý][A-Za-zÀ-ÿ&\-]+(?: [A-ZÀ-Ý][A-Za-zÀ-ÿ&\-]+){0,3} S\.?A\.?)", t)
    if m:
        info["Dénomination"], src["Dénomination"] = _nettoyer_nom(m.group(1)), "document"
    else:
        info["Dénomination"], src["Dénomination"] = re.sub(r"\.[a-z]+$", "", nom_fichier), "nom du fichier"
    m = re.search(r"nombre d.actions[^\d\n]{0,40}([\d][\d . ]*)", t, re.I)
    if m and parse_nombre(m.group(1)):
        info["Nombre d'actions"], src["Nombre d'actions"] = parse_nombre(m.group(1)), "document"
    m = re.search(r"valeur nominale[^\d\n]{0,40}([\d][\d ,.]*)\s*(?:dirhams|dh|mad)", t, re.I)
    if m and parse_nombre(m.group(1)):
        info["Valeur nominale (MAD)"], src["Valeur nominale (MAD)"] = parse_nombre(m.group(1)), "document"
    m = re.search(r"cours de r[ée]f[ée]rence[^\d\n]{0,30}([\d][\d ,.]*)", t, re.I)
    if m and parse_nombre(m.group(1)):
        info["Cours de référence (MAD)"], src["Cours de référence (MAD)"] = parse_nombre(m.group(1)), "document"
    m = re.search(r"(?:cl[ôo]tur[ée]s? (?:au|le)|exercice clos le|arr[êe]t[ée]s? au)\s*(\d{1,2}[/ .-]\w+[/ .-]\d{4})", t, re.I)
    if m:
        info["Date de clôture"], src["Date de clôture"] = m.group(1), "document"
    tn = sans_accent(t)
    if re.search(r"non cotee? a la bourse|societe non cotee", tn):
        info["Société cotée (Oui/Non)"], src["Société cotée (Oui/Non)"] = "Non", "document"
    elif re.search(r"cotee? a la bourse de casablanca|societe cotee", tn):
        info["Société cotée (Oui/Non)"], src["Société cotée (Oui/Non)"] = "Oui", "document"
    return info, src


def _nettoyer_nom(n):
    n = n.strip(" –-,;:")
    n = n.rstrip(".")
    return n + "." if n.endswith("S.A") else n


def _unite_label(coef):
    return {1.0: "dirhams", 1000.0: "milliers de dirhams", 1_000_000.0: "millions de dirhams"}.get(coef, "dirhams")


def _resultat_section(cles, texte, nom, referentiel):
    N = {k: v["N"] * v["coef"] for k, v in cles.items()}
    N1 = {k: v["N1"] * v["coef"] for k, v in cles.items() if v["N1"] is not None}
    info, src_info = _info_depuis_texte(texte, nom)
    trace = [dict(Rubrique=LIBELLES[k], Valeur_N=N[k], Valeur_N1=N1.get(k), Source=cles[k]["ligne"]) for k in N if k in LIBELLES]
    deduit = []
    if "cp" not in N and "capital" in N and "rn" in N:
        N["cp"] = N["capital"] + N.get("reserves", 0.0) + N["rn"]
        N1["cp"] = N1.get("capital", 0.0) + N1.get("reserves", 0.0) + N1.get("rn", 0.0)
        deduit.append("Capitaux propres déduits : capital + réserves + résultat net")
    if "total_passif" not in N and "total_actif" in N:
        N["total_passif"], deduit = N["total_actif"], deduit + ["Total passif pris égal au total actif"]
    if "total_actif" not in N and "total_passif" in N:
        N["total_actif"], deduit = N["total_passif"], deduit + ["Total actif pris égal au total passif"]
    if "dettes_fin" not in N and "cp" in N:
        N["dettes_fin"], deduit = 0.0, deduit + ["Aucune dette de financement trouvée : prise égale à 0"]
    if "Valeur nominale (MAD)" not in info:
        info["Valeur nominale (MAD)"], src_info["Valeur nominale (MAD)"] = 100.0, "hypothèse (100 MAD, usage courant au Maroc)"
    if "Nombre d'actions" not in info and "capital" in N:
        info["Nombre d'actions"] = round(N["capital"] / info["Valeur nominale (MAD)"])
        src_info["Nombre d'actions"] = "déduit : capital / valeur nominale"
    coefs = [v["coef"] for v in cles.values()]
    unite = _unite_label(max(set(coefs), key=coefs.count))
    return dict(N=N, N1=N1, info=info, src_info=src_info, trace=pd.DataFrame(trace), deduit=deduit,
                manquants=[LIBELLES[k] for k in REQUIS if k not in N], unite=unite, source=nom, referentiel=referentiel)


def lire_etats(fichier, referentiel=None):
    """Retourne dict(N, N1, info, trace, manquants, unite, referentiel, variantes) ou None si rien d'exploitable.
    Un document qui contient plusieurs référentiels (sociaux et consolidés) donne une variante par référentiel."""
    nom = _nom(fichier)
    data = _octets(fichier)
    ext = nom.lower().rsplit(".", 1)[-1] if "." in nom else ""
    if ext in ("xlsx", "xlsm"):
        r = _lire_modele_excel(data)
        if r:
            r.setdefault("referentiel", "Modèle Excel")
            r["variantes"] = {r["referentiel"]: r}
            return r
    texte, lignes = lire_brut(_Fichier(nom, data))
    coef0, _ = _unite(texte)
    sections = _extraire_cles(lignes, coef0)
    if not sections:
        return None
    variantes = {k: _resultat_section(v, texte, nom, k) for k, v in sections.items()}
    ordre = [SOCIAL, CONSO] + [k for k in variantes if k not in (SOCIAL, CONSO)]
    choisi = referentiel if referentiel in variantes else next(k for k in ordre if k in variantes)
    r = dict(variantes[choisi])
    r["variantes"] = variantes
    return r


class _Fichier:
    def __init__(self, name, data):
        self.name, self._d = name, data

    def getvalue(self):
        return self._d


def _lire_modele_excel(data):
    """Modèle Excel de la plateforme (feuilles 'Etats de synthese' et 'Informations')."""
    import openpyxl
    wb = openpyxl.load_workbook(BytesIO(data), data_only=True)
    noms = {sans_accent(n): n for n in wb.sheetnames}
    if "etats de synthese" not in noms:
        return None
    lignes = [r for r in wb[noms["etats de synthese"]].iter_rows(values_only=True)]
    N, N1, trace = {}, {}, []
    inv = {sans_accent(v): k for k, v in LIBELLES.items()}
    alias = {"reserves, primes et report a nouveau": "reserves", "dettes de financement (emprunts, dettes subordonnees)": "dettes_fin",
             "resultat net de l'exercice": "rn", "resultat d'exploitation": "rex", "charges financieres (charges d'interets)": "ch_fin",
             "total capitaux propres": "cp", "dotations aux amortissements": "dotations"}
    for r in lignes[1:]:
        if not r or r[0] is None or r[1] is None:
            continue
        lab = sans_accent(r[0]).strip()
        cle = alias.get(lab) or inv.get(lab)
        if cle is None:
            continue
        try:
            N[cle] = float(r[1])
            if len(r) > 2 and r[2] is not None:
                N1[cle] = float(r[2])
            trace.append(dict(Rubrique=LIBELLES[cle], Valeur_N=N[cle], Valeur_N1=N1.get(cle), Source=str(r[0])))
        except (TypeError, ValueError):
            continue
    info, src = {}, {}
    if "informations" in noms:
        for r in wb[noms["informations"]].iter_rows(min_row=2, values_only=True):
            if r and r[0] is not None and r[1] is not None:
                info[str(r[0]).strip()] = r[1]
                src[str(r[0]).strip()] = "modèle Excel"
    if "Valeur nominale (MAD)" not in info:
        info["Valeur nominale (MAD)"], src["Valeur nominale (MAD)"] = 100.0, "hypothèse"
    if "Nombre d'actions" not in info and "capital" in N:
        info["Nombre d'actions"] = round(N["capital"] / float(info["Valeur nominale (MAD)"]))
        src["Nombre d'actions"] = "déduit"
    if "Dénomination" not in info:
        info["Dénomination"], src["Dénomination"] = "Société", "défaut"
    return dict(N=N, N1=N1, info=info, src_info=src, trace=pd.DataFrame(trace), deduit=[],
                manquants=[LIBELLES[k] for k in REQUIS if k not in N], unite="dirhams", source="modèle Excel")


# ------------------------------------------------------------------ opération existante
_MOIS = "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre"
_DATE = rf"\d{{1,2}}(?:er)?\s+(?:{_MOIS})\s+\d{{4}}"


def _montant(s):
    v = parse_nombre(s)
    return v


def _type_operation(t):
    tn = sans_accent(t)
    sc = {"emprunt": tn.count("obligat") + 3 * tn.count("emprunt obligataire"),
          "augmentation": 3 * tn.count("augmentation de capital") + 2 * tn.count("droit preferentiel"),
          "ipo": 3 * tn.count("introduction en bourse") + tn.count("offre a prix ferme"),
          "fa": 3 * tn.count("fusion") + 3 * tn.count("offre publique d'achat") + 2 * tn.count("acquisition")}
    best = max(sc, key=sc.get)
    return best if sc[best] >= 3 else None


def _tranches(texte):
    plat = re.sub(r"\s+", " ", texte)
    marque = re.compile(r"une tranche\s*[«\"“]\s*([A-F])\s*[»\"”]", re.I)
    pos = [(m.start(), m.group(1).upper()) for m in marque.finditer(plat)]
    morceaux = {}
    for i, (p, code) in enumerate(pos):
        fin = pos[i + 1][0] if i + 1 < len(pos) else p + 900
        morceaux[code] = morceaux.get(code, "") + " " + plat[p:min(fin, p + 900)]
    out = []
    for code in sorted(morceaux):
        ch = morceaux[code]
        t = dict(code=code)
        m = re.search(r"maturit[ée] de (\d+) ans?", ch, re.I)
        t["maturite"] = int(m.group(1)) if m else None
        debut = ch[:330]
        ordre = [(m.start(), n) for n, rx in (("Révisable", r"r[ée]visable"), ("Variable", r"variable"), ("Fixe", r"\bfixe\b"))
                 for m in [re.search(rx, debut, re.I)] if m]
        t["taux_type"] = min(ordre)[1] if ordre else None
        m = re.search(r"plafond de ([\d .]+?)\s*(?:de )?(?:dirhams|dh|mad)", ch, re.I)
        t["plafond"] = _montant(m.group(1)) if m else None
        m = re.search(r"entre (\d+(?:,\d+)?) et (\d+(?:,\d+)?) points", ch, re.I)
        t["prime_min"], t["prime_max"] = (parse_nombre(m.group(1)), parse_nombre(m.group(2))) if m else (None, None)
        t["cotee"] = False if re.search(r"non cot[ée]e", ch, re.I) else (True if re.search(r"cot[ée]e", ch, re.I) else None)
        t["remboursement"] = "In fine" if re.search(r"in fine", ch, re.I) else None
        out.append(t)
    return out


def lire_operation(fichier):
    """Extrait les caractéristiques d'une opération déjà rédigée. Retourne un dict (valeurs None si non trouvées)."""
    texte, lignes = lire_brut(fichier)
    plat = re.sub(r"\s+", " ", texte)
    op = dict(source=_nom(fichier), type=_type_operation(plat), champs_trouves=0)
    m = re.search(r"NOTE D.OP[ÉE]RATION\s+(.{2,60}?)\s+(?:[ÉE]MISSION|AUGMENTATION|INTRODUCTION|OFFRE)", plat, re.I)
    em = re.search(r"\b([A-ZÀ-Ý][A-Za-zÀ-ÿ&\-]+(?: [A-ZÀ-Ý][A-Za-zÀ-ÿ&\-]+){0,3} S\.?A\.?)", plat)
    op["emetteur"] = _nettoyer_nom(m.group(1) if m else (em.group(1) if em else "")) or None
    m = re.search(r"montant (?:global )?(?:nominal )?maximum[^\d]{0,80}?([\d][\d .]{5,})\s*(?:de )?(?:MAD|dirhams|DH)", plat, re.I)
    op["montant_max"] = _montant(m.group(1)) if m else None
    if not op["montant_max"]:
        m = re.search(r"([\d][\d .]{7,})\s*(?:de )?(?:MAD|dirhams)", plat)
        op["montant_max"] = _montant(m.group(1)) if m else None
    m = re.search(r"valeur nominale (?:unitaire )?(?:de |d.une valeur nominale unitaire de )?(?:MAD )?([\d][\d .]{2,})\s*(?:de )?(?:dirhams|dh|mad)?", plat, re.I)
    op["nominal"] = _montant(m.group(1)) if m else None
    op["nb_titres"] = round(op["montant_max"] / op["nominal"]) if op["montant_max"] and op["nominal"] else None
    m = re.search(r"(VI/EM/\d{3}/\d{4})", plat)
    op["visa"] = m.group(1) if m else None
    m = re.search(rf"vis[ée] par l.AMMC en date du ({_DATE})", plat, re.I)
    op["date_visa"] = m.group(1) if m else None
    m = re.search(rf"[Dd]ate de jouissance\s*:?\s*({_DATE})", plat)
    op["jouissance"] = m.group(1) if m else None
    m = re.search(rf"[Pp][ée]riode de souscription\s*:?\s*du (\d{{1,2}}(?: (?:{_MOIS}))?(?: \d{{4}})?) au ({_DATE})", plat)
    op["souscription"] = f"du {m.group(1)} au {m.group(2)}" if m else None
    m = re.search(r"frais de l.op[ée]ration[^%]{0,120}?(\d+(?:,\d+)?) ?% ?(?:HT)?", plat, re.I)
    op["frais_pct"] = parse_nombre(m.group(1)) / 100 if m else None
    op["garantie"] = "Aucune" if re.search(r"aucune garantie|n.est assortie d.aucune garantie", plat, re.I) else None
    op["notation"] = "Aucune notation demandée" if re.search(r"pas fait l.objet d.une demande de notation", plat, re.I) else None
    op["allocation"] = "Adjudication à la française" if re.search(r"adjudication [àa] la fran", plat, re.I) else None
    op["investisseurs"] = "Investisseurs qualifiés de droit marocain" if re.search(r"investisseurs qualifi", plat, re.I) else None
    op["cotation"] = "Non cotée" if re.search(r"non cot[ée]e", plat, re.I) else ("Cotée" if re.search(r"cot[ée]es? [àa] la bourse", plat, re.I) else None)
    obj = [x.group(1) for x in re.finditer(r"OBJECTIFS? DE L.OP[ÉE]RATION\s+(.{150,900}?)\s+(?:VII\.|GARANTIE DE BONNE FIN)", plat)]
    op["objectif"] = max(obj, key=len).strip() if obj else None
    op["tranches"] = _tranches(texte) if op["type"] == "emprunt" else []
    if op["tranches"]:
        for t in op["tranches"]:
            if t["plafond"] and op["nominal"]:
                t["titres_max"] = int(t["plafond"] // op["nominal"])
    op["champs_trouves"] = sum(1 for k, v in op.items() if k not in ("source", "champs_trouves") and v)
    return op
