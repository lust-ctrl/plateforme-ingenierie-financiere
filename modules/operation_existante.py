"""Étude d'une opération déjà rédigée (note d'opération, prospectus) : analyse du scénario existant,
scénarios alternatifs, score expliqué et synthèse."""
import pandas as pd
import streamlit as st

from modules import etats_synthese
from modules.emprunt_obligataire import echeancier
from documents import graphiques

# Courbe de référence (taux actuariels, par maturité en années). Hypothèse de travail : reconstituée à partir des taux
# faciaux publiés pour l'émission OCP de décembre 2024 (taux facial - prime de risque). À actualiser pour une autre date.
COURBE_DEFAUT = {1: 0.0276, 10: 0.0336, 15: 0.0358, 20: 0.0384, 30: 0.0439}


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=2):
    return fmt(x * 100, d) + " %"


def interp(courbe, m):
    pts = sorted(courbe.items())
    if m <= pts[0][0]:
        return pts[0][1]
    for (a, ra), (b, rb) in zip(pts, pts[1:]):
        if a <= m <= b:
            return ra + (rb - ra) * (m - a) / (b - a)
    return pts[-1][1]


def tranches(op, courbe):
    """Taux facial attendu de chaque tranche = taux de référence + prime de risque (milieu de la fourchette)."""
    out = []
    for t in op["tranches"]:
        if not t["maturite"]:
            continue
        ref = interp(courbe, 1 if t["taux_type"] == "Révisable" else t["maturite"])
        pmin = (t["prime_min"] if t["prime_min"] is not None else 40.0) / 1e4
        pmax = (t["prime_max"] if t["prime_max"] is not None else 40.0) / 1e4
        out.append(dict(code=t["code"], maturite=t["maturite"], type=t["taux_type"] or "Fixe", ref=ref, pmin=pmin, pmax=pmax,
                        taux=ref + (pmin + pmax) / 2, taux_min=ref + pmin, taux_max=ref + pmax, plafond=t["plafond"] or 0.0))
    return out


def _mix_existant(tr, montant):
    tot = sum(t["plafond"] for t in tr)
    if tot <= 0:
        return {t["code"]: montant / len(tr) for t in tr}
    return {t["code"]: montant * t["plafond"] / tot for t in tr}


def definir_scenarios(tr, montant, nominal):
    """Scénario existant + scénarios alternatifs (poids par tranche et mode de remboursement)."""
    codes = [t["code"] for t in tr]
    par_mat = sorted(tr, key=lambda t: t["maturite"])
    court = [t for t in par_mat if t["maturite"] <= 10]
    long_ = [t for t in par_mat if t["maturite"] >= 15]
    fixes10 = [t for t in court if t["type"] != "Révisable"]
    sc = []
    sc.append(("Scénario existant : répartition proportionnelle aux plafonds des tranches", _mix_existant(tr, montant), "In fine", True))
    sc.append(("Équilibré : même montant sur chaque tranche", {c: montant / len(codes) for c in codes}, "In fine", False))
    if fixes10:
        b = fixes10[0]["code"]
        sc.append((f"Tranche {b} seule (10 ans, taux fixe)", {b: montant}, "In fine", False))
        sc.append((f"Tranche {b} seule, amortissement constant", {b: montant}, "Amortissement constant", False))
        sc.append((f"Tranche {b} seule, annuité constante", {b: montant}, "Annuité constante", False))
    if court and long_:
        w = {}
        cc = [t["code"] for t in court]
        cl = [t["code"] for t in long_]
        for c in cc:
            w[c] = 0.4 * montant / len(cc)
        for c in cl:
            w[c] = 0.6 * montant / len(cl)
        sc.append(("Barbell : 40 % court terme, 60 % long terme", w, "In fine", False))
    if long_:
        sc.append(("Allongé : uniquement les tranches longues", {t["code"]: montant / len(long_) for t in long_}, "In fine", False))
    if court:
        sc.append(("Raccourci : uniquement les tranches de 10 ans", {t["code"]: montant / len(court) for t in court}, "In fine", False))
    # montants arrondis au nominal
    res = []
    for nom, w, mode, ex in sc:
        w2 = {c: (round(m / nominal) * nominal if nominal else m) for c, m in w.items() if m > 0}
        res.append(dict(nom=nom, poids=w2, mode=mode, existant=ex))
    return res


def evaluer(sc, tr, S=None):
    """Flux annuels agrégés et indicateurs d'un scénario."""
    par = {t["code"]: t for t in tr}
    flux = {}
    tot = sum(sc["poids"].values())
    cout = sum(m * par[c]["taux"] for c, m in sc["poids"].items()) / tot
    for c, m in sc["poids"].items():
        t = par[c]
        df = echeancier(m, t["taux"], t["maturite"], 1, sc["mode"], 0.0)
        for _, r in df.iterrows():
            k = int(r["Période"])
            a = flux.setdefault(k, dict(Année=k, Intérêt=0.0, Amortissement=0.0))
            a["Intérêt"] += r["Intérêt"]
            a["Amortissement"] += r["Amortissement"]
    df = pd.DataFrame(sorted(flux.values(), key=lambda r: r["Année"]))
    df["Flux total"] = df["Intérêt"] + df["Amortissement"]
    y = cout
    vp = sum(f / (1 + y) ** k for k, f in zip(df["Année"], df["Flux total"]))
    dur = sum(k * f / (1 + y) ** k for k, f in zip(df["Année"], df["Flux total"])) / vp
    rev = sum(m for c, m in sc["poids"].items() if par[c]["type"] == "Révisable") / tot
    long15 = sum(m for c, m in sc["poids"].items() if par[c]["maturite"] >= 15) / tot
    conc = df["Amortissement"].max() / tot
    m = dict(montant=tot, cout=cout, duree=dur, interets=df["Intérêt"].sum(), conc=conc, rev=rev, long15=long15,
             int1=df["Intérêt"].iloc[0], pic=df["Flux total"].max() / tot, flux=df,
             mat_moy=sum(m_ * par[c]["maturite"] for c, m_ in sc["poids"].items()) / tot)
    if S:
        m["couv"] = S["rex"] / (S["chf"] + m["int1"]) if S.get("rex") is not None and S.get("chf") is not None else None
        m["end"] = (S["dettes"] + tot) / S["cp"]
        m["aut"] = S["cp"] / (S["tp"] + tot)
    return m


def noter(m, courbe, S=None):
    """Critères explicites ; retourne (liste, score%)."""
    ref10 = interp(courbe, 10)
    C = [
        ("Adéquation durée / financement long", "Duration moyenne ≥ 7 ans", f"{fmt(m['duree'])} ans", "≥ 7 ans", m["duree"] >= 7, 2,
         "Un investissement industriel de long terme se finance par une dette de duration comparable."),
        ("Coût de financement", "Coût moyen pondéré ≤ taux 10 ans + 100 pb", f"{pct(m['cout'])} contre {pct(ref10 + 0.01)}", f"≤ {pct(ref10 + 0.01)}",
         m["cout"] <= ref10 + 0.01, 2, "Un coût trop au-dessus du taux 10 ans traduit un allongement coûteux."),
        ("Risque de taux", "Part à taux révisable ≤ 20 %", pct(m["rev"], 1), "≤ 20 %", m["rev"] <= 0.20, 1,
         "Un taux révisable expose le résultat à la remontée des taux."),
        ("Concentration du refinancement", "Plus forte part du principal remboursée une même année ≤ 50 %", pct(m["conc"], 1), "≤ 50 %",
         m["conc"] <= 0.50, 2, "Un remboursement concentré crée un mur de refinancement."),
    ]
    if S:
        couv = m.get("couv")
        C += [("Couverture des intérêts", "REX / (charges financières + intérêts de l'émission) ≥ 2,5 x",
               "non calculable" if couv is None else f"{fmt(couv)} x", "≥ 2,5 x", None if couv is None else couv >= 2.5, 2,
               "Les intérêts doivent rester largement couverts."),
              ("Endettement après émission", "(Dettes + émission) / capitaux propres ≤ 150 %", pct(m["end"], 0), "≤ 150 %", m["end"] <= 1.5, 2,
               "Contrôle du poids de la dette."),
              ("Autonomie après émission", "Capitaux propres / (total passif + émission) ≥ 25 %", pct(m["aut"], 1), "≥ 25 %", m["aut"] >= 0.25, 1,
               "Maintien d'une structure financière solide.")]
    ev = [c for c in C if c[4] is not None]
    tot = sum(c[5] for c in ev)
    gagne = sum(c[5] for c in ev if c[4])
    return C, (100 * gagne / tot if tot else 0.0), gagne, tot


def table_notes(C):
    rows = []
    for lab, regle, val, seuil, ok, w, pq in C:
        rows.append({"Critère": lab, "Règle": regle, "Valeur": val, "Seuil": seuil,
                     "Résultat": "Non évaluable" if ok is None else ("Satisfait" if ok else "Non satisfait"),
                     "Poids": w, "Points": "-" if ok is None else (w if ok else 0), "Pourquoi ce critère": pq})
    return pd.DataFrame(rows)


def analyser(op, courbe, S=None, montant=None):
    tr = tranches(op, courbe)
    montant = montant or op["montant_max"]
    nominal = op.get("nominal") or 100_000.0
    scs = definir_scenarios(tr, montant, nominal)
    out = []
    for sc in scs:
        m = evaluer(sc, tr, S)
        C, score, g, t = noter(m, courbe, S)
        out.append(dict(sc, m=m, criteres=C, score=score, pts=g, pts_max=t))
    return dict(tr=tr, scenarios=out, montant=montant, courbe=courbe, S=S)


def synthese(a, op):
    ex = next(s for s in a["scenarios"] if s["existant"])
    best = max(a["scenarios"], key=lambda s: (s["score"], -s["m"]["cout"]))
    m = ex["m"]
    nom = op.get("emetteur") or "L'émetteur"
    txt = [f"{nom} émet {fmt(a['montant'], 0)} MAD en {len(a['tr'])} tranches de maturités {', '.join(str(t['maturite']) for t in a['tr'])} ans "
           f"(plafonds cumulés supérieurs au montant : les tranches se concurrencent à l'adjudication)."]
    txt.append(f"Selon la répartition proportionnelle aux plafonds, le coût moyen pondéré ressortirait à {pct(m['cout'])}, la duration à "
               f"{fmt(m['duree'])} ans, la charge d'intérêts de la première année à {fmt(m['int1'], 0)} MAD et la plus forte part du principal "
               f"remboursée une même année à {pct(m['conc'], 0)} du total. Le scénario existant obtient {ex['pts']} points sur {ex['pts_max']} "
               f"({fmt(ex['score'], 0)} %).")
    if best is ex or best["score"] < ex["score"] - 1e-9:
        txt.append("Aucun des scénarios alternatifs testés ne fait mieux : la structure retenue par l'émetteur est cohérente avec les critères appliqués.")
    elif abs(best["score"] - ex["score"]) <= 1e-9:
        gain = ex["m"]["cout"] - best["m"]["cout"]
        txt.append(f"Le scénario existant est validé : aucun alternatif n'obtient un meilleur score. À score égal, le scénario « {best['nom']} » "
                   f"coûterait {pct(best['m']['cout'])} en moyenne ({'soit ' + fmt(gain * 1e4, 0) + ' pb de moins' if gain > 0 else 'soit plus cher'}), "
                   f"avec une duration de {fmt(best['m']['duree'])} ans contre {fmt(m['duree'])} ans : le gain de coût s'obtient en raccourcissant la dette, "
                   f"ce qui doit être arbitré avec la durée de vie des actifs financés.")
    else:
        gain = ex["m"]["cout"] - best["m"]["cout"]
        txt.append(f"Le scénario « {best['nom']} » obtient un meilleur score ({fmt(best['score'], 0)} % contre {fmt(ex['score'], 0)} %), avec un coût moyen de "
                   f"{pct(best['m']['cout'])} ({'économie' if gain > 0 else 'surcoût'} de {fmt(abs(gain) * 1e4, 0)} pb par rapport à l'existant) "
                   f"et une duration de {fmt(best['m']['duree'])} ans.")
    ven = [s for s in a["scenarios"] if s["m"]["conc"] > 0.5]
    if ven:
        txt.append("Attention : la concentration du remboursement sur une seule échéance dépasse 50 % pour " + ", ".join(s["nom"].split(" :")[0].split(" (")[0].strip() for s in ven) + ".")
    return " ".join(txt), best, ex


def eclairage(a, op, e):
    """Mise en regard de l'émission existante avec les états de synthèse et les scénarios de la plateforme."""
    from modules import moteur
    S = a["S"]
    ex = next(x for x in a["scenarios"] if x["existant"])
    m = ex["m"]
    N = a["montant"]
    avant = dict(aut=S["cp"] / S["tp"], end=S["dettes"] / S["cp"],
                 couv=(S["rex"] / S["chf"]) if S.get("rex") is not None and S.get("chf") else None)
    apres = dict(aut=m["aut"], end=m["end"], couv=m.get("couv"))
    tab = pd.DataFrame([
        ["Autonomie financière", pct(avant["aut"], 1), pct(apres["aut"], 1), "≥ 25 %"],
        ["Endettement (dettes / capitaux propres)", pct(avant["end"], 0), pct(apres["end"], 0), "≤ 150 %"],
        ["Couverture des intérêts", "n.c." if avant["couv"] is None else fmt(avant["couv"]) + " x",
         "n.c." if apres["couv"] is None else fmt(apres["couv"]) + " x", "≥ 2,5 x"]],
        columns=["Indicateur", "Avant l'émission", "Après l'émission", "Seuil"])
    res = moteur.analyser(e["N"], e["N1"], e["info"])
    txt = (f"Sur la base des états de synthèse ({e.get('referentiel') or 'document chargé'}), l'émission de {fmt(N / 1e9, 2)} milliards MAD porterait l'endettement de "
           f"{pct(avant['end'], 0)} à {pct(apres['end'], 0)} des capitaux propres et l'autonomie de {pct(avant['aut'], 1)} à {pct(apres['aut'], 1)}")
    if apres["couv"] is not None:
        txt += f" ; la couverture des intérêts passerait de {fmt(avant['couv'])} x à {fmt(apres['couv'])} x"
    txt += "."
    if S.get("rn") is not None and S["rn"] < 0:
        txt += (" Le résultat net de l'exercice étant négatif, la couverture des intérêts est pénalisée : si le document contient aussi des comptes "
                "consolidés, ils reflètent mieux la capacité du groupe.")
    elif apres["couv"] is not None and apres["couv"] < 2.5:
        txt += " La couverture des intérêts est inférieure au seuil de 2,5 x : c'est le principal point de vigilance."
    if res["reco"]:
        txt += f" Sur ces mêmes états, la plateforme recommande en priorité : {moteur.NOMS[res['reco']]}."
    return dict(tab=tab, res=res, texte=txt, avant=avant, apres=apres)


def afficher():
    st.title("Opération existante")
    op = etats_synthese.operation_courante()
    e = etats_synthese.courant()
    if op is None:
        st.info("Chargez d'abord une note d'opération (PDF, Word ou Excel) dans l'onglet Documents : la plateforme "
                "en extrait les caractéristiques, étudie le scénario retenu et propose des alternatives.")
        return
    if op["type"] != "emprunt" or not op.get("tranches"):
        st.warning(f"Le document est identifié comme : {etats_synthese._nom_type(op['type'])}. L'étude détaillée du scénario existant est "
                   "disponible pour les emprunts obligataires. Pour les autres opérations, chargez les états de synthèse de la société : "
                   "l'onglet Recommandation calcule alors les scénarios possibles.")
        return
    nom = op.get("emetteur") or "Émetteur"
    st.markdown(f"### {nom} : emprunt obligataire de {fmt(op['montant_max'] / 1e9, 2)} milliards MAD")
    c = st.columns(4)
    c[0].metric("Montant maximal", f"{fmt(op['montant_max'] / 1e9, 1)} Md MAD")
    c[1].metric("Tranches", len(op["tranches"]))
    c[2].metric("Valeur nominale", f"{fmt(op['nominal'], 0)} MAD")
    c[3].metric("Frais estimés", f"{fmt((op.get('frais_pct') or 0) * 100)} % HT" if op.get("frais_pct") else "n.c.")
    st.caption(f"Visa AMMC : {op.get('visa') or 'non trouvé'} ; souscription {op.get('souscription') or 'non trouvée'} ; jouissance {op.get('jouissance') or 'non trouvée'}.")

    with st.expander("Courbe de référence utilisée (hypothèse de travail, publiée par Bank Al-Maghrib à la date de l'opération)", expanded=False):
        st.caption("Le document ne publie que les primes de risque ; le taux facial = taux de référence + prime. La courbe ci-dessous est celle "
                   "de décembre 2024, reconstituée à partir des taux faciaux publiés (à vérifier et à actualiser). Elle peut être modifiée.")
        ed = st.data_editor(pd.DataFrame({"Maturité (ans)": list(COURBE_DEFAUT), "Taux de référence (%)": [v * 100 for v in COURBE_DEFAUT.values()]}),
                            hide_index=True, key="courbe_ed", width="stretch")
        courbe = {int(r["Maturité (ans)"]): float(r["Taux de référence (%)"]) / 100 for _, r in ed.iterrows()}
    S = None
    from modules import moteur
    if e is not None:
        S = moteur.base(e["N"], e["info"])
        st.info(f"États de synthèse de {S['nom']} chargés : les critères de capacité (couverture, endettement, autonomie) sont évalués.")
    else:
        st.caption("Aucun état de synthèse chargé : les critères de capacité financière sont marqués « non évaluables » et écartés du score. "
                   "Chargez le bilan et le CPC de l'émetteur pour les activer.")

    a = analyser(op, courbe, S)
    tr = a["tr"]

    st.markdown("### 1. Les tranches du document")
    t = pd.DataFrame([dict(Tranche=x["code"], Maturité=f"{x['maturite']} ans", Taux=x["type"], Référence=pct(x["ref"]),
                           Prime=f"{fmt(x['pmin'] * 1e4, 0)} à {fmt(x['pmax'] * 1e4, 0)} pb",
                           Taux_facial_attendu=f"{pct(x['taux_min'])} à {pct(x['taux_max'])}", Plafond=fmt(x["plafond"], 0))
                      for x in tr])
    st.dataframe(t.rename(columns={"Taux_facial_attendu": "Taux facial attendu", "Référence": "Taux de référence"}))
    st.caption("Taux facial = taux de référence correspondant à la maturité + prime de risque. Tranche révisable : référence sur 52 semaines (supposée constante).")
    graphiques.courbe(pd.DataFrame({"Maturité (ans)": [x["maturite"] for x in tr if x["type"] != "Révisable"],
                                    "Taux facial attendu (%)": [x["taux"] * 100 for x in tr if x["type"] != "Révisable"]}),
                      "Maturité (ans)", "Taux facial attendu (%)", "Courbe des taux faciaux attendus (tranches à taux fixe)")

    st.markdown("### 2. Scénario existant et scénarios proposés")
    tab = pd.DataFrame([dict(Scénario=s["nom"], Score=f"{fmt(s['score'], 0)} %", Coût_moyen=pct(s["m"]["cout"]), Duration=fmt(s["m"]["duree"]) + " ans",
                             Intérêts_année_1=fmt(s["m"]["int1"], 0), Intérêts_totaux=fmt(s["m"]["interets"], 0),
                             Concentration=pct(s["m"]["conc"], 0)) for s in a["scenarios"]])
    tab = tab.rename(columns={"Coût_moyen": "Coût moyen", "Intérêts_année_1": "Intérêts année 1 (MAD)", "Intérêts_totaux": "Intérêts totaux (MAD)",
                              "Concentration": "Pic de remboursement"})
    st.dataframe(tab)
    graphiques.barres(pd.DataFrame({"Scénario": [f"S{i + 1}" for i in range(len(a["scenarios"]))], "Score (%)": [s["score"] for s in a["scenarios"]]}),
                      "Scénario", "Score (%)", "Score de chaque scénario (S1 = scénario existant)", fmt_y=".0f")
    st.caption("Numérotation : " + " ; ".join(f"S{i + 1} = {s['nom']}" for i, s in enumerate(a["scenarios"])))

    st.markdown("### 3. Synthèse")
    texte, best, ex = synthese(a, op)
    st.success(texte)

    if S:
        st.markdown("### 4. Éclairage des états de synthèse et analyse de la plateforme")
        ec = eclairage(a, op, e)
        st.dataframe(ec["tab"])
        st.info(ec["texte"])
        res = ec["res"]
        st.markdown("**Ce que la plateforme recommande pour cette société**")
        st.dataframe(moteur.table_classement(res))
        eb = res["scenarios"].get("emprunt") or []
        if eb:
            st.markdown("**Meilleurs scénarios d'emprunt calculés par la plateforme (comparés à l'émission existante)**")
            st.dataframe(pd.DataFrame([dict(Scénario=x["params"], Verdict=x["avis"]["verdict"], Score=f"{fmt(x['score'] * 100, 0)} %",
                                            Montant=fmt(x["d"]["N"], 0) + " MAD") for x in eb[:5]]))
            st.caption(f"Montant de l'émission existante : {fmt(a['montant'], 0)} MAD.")
        a["eclairage"] = ec
    st.markdown("### 5. Détail d'un scénario" if S else "### 4. Détail d'un scénario")
    choix = st.selectbox("Scénario affiché", range(len(a["scenarios"])), format_func=lambda i: f"S{i + 1} : {a['scenarios'][i]['nom']}", key="sc_exist")
    s = a["scenarios"][choix]
    st.markdown("**Répartition par tranche**")
    st.dataframe(pd.DataFrame([dict(Tranche=c, Montant=fmt(m, 0), Part=pct(m / s["m"]["montant"], 1), Mode=s["mode"]) for c, m in s["poids"].items()]))
    graphiques.echeancier(s["m"]["flux"])
    f = s["m"]["flux"].copy()
    for col in ("Intérêt", "Amortissement", "Flux total"):
        f[col] = f[col].map(lambda v: fmt(v, 0))
    with st.expander("Échéancier agrégé (MAD)"):
        st.dataframe(f)
    st.markdown("**Comment le score est calculé**")
    st.dataframe(table_notes(s["criteres"]))
    st.markdown(f"**Score = {s['pts']} points obtenus / {s['pts_max']} points évaluables = {fmt(s['score'], 1)} %**")
    st.caption("Les formules : coût moyen = Σ (montant × taux facial) / Σ montant ; duration = Σ k × flux_k / (1 + coût)^k / valeur actuelle ; "
               "concentration = plus grand remboursement annuel de principal / montant total.")
    st.markdown("### Document de synthèse")
    if st.button("Générer l'étude (Word et PDF)", key="gen_exist"):
        from documents import rapports
        with st.spinner("Rédaction..."):
            doc = rapports.note_existante(a, op, texte + ((' ' + a['eclairage']['texte']) if a.get('eclairage') else ''), a.get('eclairage'))
            st.session_state["docs_exist"] = dict(docx=rapports.vers_docx(doc), pdf=rapports.vers_pdf(doc))
    D = st.session_state.get("docs_exist")
    if D:
        c = st.columns(2)
        c[0].download_button("Étude (Word)", D["docx"], "etude_operation_existante.docx", key="dl_ex_w")
        c[1].download_button("Étude (PDF)", D["pdf"], "etude_operation_existante.pdf", key="dl_ex_p")
