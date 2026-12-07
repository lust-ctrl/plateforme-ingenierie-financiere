import pandas as pd
import streamlit as st
from documents.generateur import communique_fa, note_fa
from modules import reglementation, etats_synthese
from documents.avis import calculer, afficher_avis


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def _num(d, k):
    x = d.get(k)
    return None if x is None or pd.isna(x) else float(x)


def societe(N, info):
    return dict(N=int(info["Nombre d'actions"]), cp=_num(N, "cp"), tp=_num(N, "total_passif"),
                dettes=_num(N, "dettes_fin"), rn=_num(N, "rn"), rex=_num(N, "rex"),
                chf=_num(N, "ch_fin"), dot=_num(N, "dotations"), nom=str(info["Dénomination"]))


def valorisation(S, per_s, mult_s):
    ebe = S["rex"] + S["dot"] if S["rex"] is not None and S["dot"] is not None else None
    vals = {}
    if per_s and S["rn"] > 0:
        vals["Multiple de résultat (PER sectoriel)"] = per_s * S["rn"]
    if mult_s and ebe:
        vals["Multiple d'EBE (VE/EBE sectoriel, dettes déduites)"] = mult_s * ebe - S["dettes"]
    return vals, ebe


def calcul_fa(A, T, p):
    vals, ebe_t = valorisation(T, p["per_s"], p["mult_s"])
    if not vals:
        return None
    v_auto = sum(vals.values()) / len(vals)
    v100 = v_auto * (1 + p["prime"])
    prix = v100 * p["pct"]
    frais = p["frais"] * prix
    dette_new = p["cash"] * prix + frais
    eq_new = (1 - p["cash"]) * prix
    n_new = eq_new / A["P"]
    N_pf = A["N"] + n_new
    interets = dette_new * p["taux"]
    rn_pf = A["rn"] + p["pct"] * T["rn"] + (p["syn"] - interets) * (1 - p["imp"])
    bpa_av, bpa_pf = A["rn"] / A["N"], rn_pf / N_pf
    s_star = (bpa_av * N_pf - A["rn"] - p["pct"] * T["rn"]) / (1 - p["imp"]) + interets
    goodwill = prix - p["pct"] * T["cp"]
    total = A["tp"] + T["tp"] + goodwill
    cp_tot = A["cp"] + eq_new - frais + (1 - p["pct"]) * T["cp"]
    dettes_pf = A["dettes"] + T["dettes"] + dette_new
    couv = None
    if None not in (A["rex"], T["rex"], A["chf"], T["chf"]) and (A["chf"] + T["chf"] + interets) > 0:
        couv = (A["rex"] + T["rex"] + p["syn"]) / (A["chf"] + T["chf"] + interets)
    return dict(vals=vals, v_auto=v_auto, v100=v100, prix=prix, prix_action=v100 / T["N"], frais=frais,
                dette_new=dette_new, eq_new=eq_new, n_new=n_new, N_pf=N_pf,
                parite=((1 - p["cash"]) * v100 / T["N"]) / A["P"], interets=interets, rn_pf=rn_pf,
                bpa_av=bpa_av, bpa_pf=bpa_pf, relution=bpa_pf / bpa_av - 1, s_star=s_star, goodwill=goodwill,
                total=total, cp_tot=cp_tot, dettes_pf=dettes_pf, aut_pf=cp_tot / total, end_pf=dettes_pf / cp_tot,
                couv=couv, per_paye=v100 / T["rn"] if T["rn"] > 0 else None,
                ve_ebe_paye=(v100 + T["dettes"]) / ebe_t if ebe_t else None,
                det_acq=A["N"] / N_pf, det_vend=n_new / N_pf)


def afficher():
    st.title("Fusion-acquisition")

    etats = etats_synthese.courant()
    if etats is None:
        st.info("Chargez d'abord l'état de synthèse de l'acquéreur dans la section « États de synthèse ».")
        return
    A = societe(etats["N"], etats["info"])
    cours = _num({"c": etats["info"].get("Cours de référence (MAD)")}, "c")

    # ---------- 1. CIBLE ----------
    st.subheader("Société cible")
    st.write(f"Acquéreur : **{A['nom']}**. Chargez l'état de synthèse de la cible (même modèle).")
    fichier = st.file_uploader("État de synthèse de la cible", type=["xlsx"], key="fa_cible")
    if fichier is None:
        st.info("Aucun fichier chargé pour la cible.")
        return
    try:
        Nc, _, infoc = etats_synthese.lire(fichier)
    except Exception as err:
        st.error(f"Lecture impossible : {err}")
        return
    ctrl, manquants = etats_synthese.controler(Nc, infoc)
    if manquants:
        st.error("Rubriques obligatoires non renseignées pour la cible : " + ", ".join(manquants))
        return
    for ok, msg in ctrl:
        (st.success if ok else st.warning)(("Cible, conforme : " if ok else "Cible, à corriger : ") + msg)
    T = societe(Nc, infoc)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Résultat net de la cible", fmt(T["rn"], 0))
    c2.metric("Capitaux propres de la cible", fmt(T["cp"], 0))
    c3.metric("Dettes de la cible", fmt(T["dettes"], 0))
    c4.metric("Résultat net de l'acquéreur", fmt(A["rn"], 0))

    # ---------- 2. PARAMÈTRES ----------
    st.subheader("Valorisation et conditions de l'opération")
    m1, m2 = st.columns(2)
    per_s = m1.number_input("PER médian du secteur", min_value=0.1, value=None, step=0.5)
    mult_s = m2.number_input("Multiple VE/EBE médian du secteur", min_value=0.1, value=None, step=0.5)
    o1, o2, o3 = st.columns(3)
    prime_ = o1.number_input("Prime de contrôle (%)", min_value=0.0, max_value=100.0, value=None)
    pct_ = o2.number_input("Part du capital acquise (%)", min_value=1.0, max_value=100.0, value=None)
    cash_ = o3.number_input("Part du prix payée en numéraire (%)", min_value=0.0, max_value=100.0, value=None)
    q1, q2, q3, q4 = st.columns(4)
    taux_ = q1.number_input("Taux de la dette d'acquisition (%)", min_value=0.0, value=None, step=0.1)
    syn_ = q2.number_input("Synergies annuelles avant impôt (MAD, 0 si aucune)", min_value=0.0, value=None)
    imp_ = q3.number_input("Taux d'impôt (%)", min_value=0.0, max_value=60.0, value=None)
    frais_ = q4.number_input("Frais de transaction (% du prix)", min_value=0.0, value=None, step=0.1)
    if None in (prime_, pct_, cash_, taux_, syn_, imp_, frais_) or (per_s is None and mult_s is None):
        st.info("Renseignez au moins un multiple du secteur et toutes les conditions de l'opération.")
        return

    # prix de l'action de l'acquéreur : cours de référence, sinon valorisation par multiples
    if cours:
        A["P"], base = cours, "cours de référence"
    else:
        vA, _ = valorisation(A, per_s, mult_s)
        if not vA:
            st.error("Prix de l'acquéreur indisponible : fournissez un cours de référence ou des multiples exploitables.")
            return
        A["P"], base = sum(vA.values()) / len(vA) / A["N"], "valorisation par multiples"
    st.caption(f"Prix de l'action de l'acquéreur : {fmt(A['P'])} MAD ({base}).")

    p = dict(per_s=per_s, mult_s=mult_s, prime=prime_ / 100, pct=pct_ / 100, cash=cash_ / 100,
             taux=taux_ / 100, syn=syn_, imp=imp_ / 100, frais=frais_ / 100)
    r = calcul_fa(A, T, p)
    if r is None:
        st.error("Aucune méthode de valorisation exploitable pour la cible.")
        return

    # ---------- 3. RÉSULTATS ----------
    st.subheader("Opération calculée")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Prix d'acquisition (MAD)", fmt(r["prix"], 0))
    k2.metric("Prix par action de la cible", fmt(r["prix_action"]) + " MAD")
    k3.metric("PER payé", "n.d." if r["per_paye"] is None else fmt(r["per_paye"]))
    k4.metric("Écart d'acquisition (MAD)", fmt(r["goodwill"], 0))
    k5, k6, k7, k8 = st.columns(4)
    k5.metric("BPA avant opération", fmt(r["bpa_av"]) + " MAD")
    k6.metric("BPA après opération", fmt(r["bpa_pf"]) + " MAD", f"{fmt(r['relution'] * 100)} %")
    k7.metric("Actions nouvelles émises", fmt(r["n_new"], 0))
    k8.metric("Dette d'acquisition (MAD)", fmt(r["dette_new"], 0))
    if r["relution"] >= 0:
        st.success(f"Opération relutive de {fmt(r['relution'] * 100)} %"
                   + (" même sans synergies." if r["s_star"] <= 0 else f" grâce aux synergies (seuil d'équilibre : {fmt(r['s_star'], 0)} MAD avant impôt)."))
    else:
        st.warning(f"Opération dilutive de {fmt(abs(r['relution']) * 100)} % : il faudrait {fmt(r['s_star'], 0)} MAD de synergies annuelles avant impôt pour équilibrer le BPA.")

    st.subheader("Valorisation de la cible")
    lignes = [{"Méthode": k, "Capitaux propres (MAD)": fmt(v, 0)} for k, v in r["vals"].items()]
    lignes.append({"Méthode": "Valeur autonome retenue (moyenne)", "Capitaux propres (MAD)": fmt(r["v_auto"], 0)})
    lignes.append({"Méthode": f"Avec prime de contrôle de {fmt(prime_)} % (100 %)", "Capitaux propres (MAD)": fmt(r["v100"], 0)})
    st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True)

    st.subheader("Financement et parité")
    fin = pd.DataFrame({
        "Élément": ["Prix payé (MAD)", "Frais de transaction (MAD)", "Financement par dette (MAD)",
                    "Financement par actions nouvelles (MAD)", "Actions nouvelles de l'acquéreur",
                    "Parité d'échange (part payée en titres)", "Intérêts annuels de la dette d'acquisition (MAD)"],
        "Valeur": [fmt(r["prix"], 0), fmt(r["frais"], 0), fmt(r["dette_new"], 0), fmt(r["eq_new"], 0),
                   fmt(r["n_new"], 0), f"{fmt(r['parite'], 4)} action de l'acquéreur pour 1 action de la cible",
                   fmt(r["interets"], 0)],
    })
    st.dataframe(fin, hide_index=True, use_container_width=True)

    st.subheader("Situation pro forma du groupe")
    tableau = pd.DataFrame({
        "Indicateur": ["Nombre d'actions", "Résultat net (MAD)", "BPA (MAD)", "Total du bilan (MAD)",
                       "Capitaux propres (MAD)", "Autonomie financière", "Endettement (dettes / CP)",
                       "Part des actionnaires actuels de l'acquéreur"],
        "Acquéreur seul": [fmt(A["N"], 0), fmt(A["rn"], 0), fmt(r["bpa_av"]), fmt(A["tp"], 0), fmt(A["cp"], 0),
                           fmt(A["cp"] / A["tp"] * 100) + " %", fmt(A["dettes"] / A["cp"] * 100, 0) + " %", "100 %"],
        "Groupe après opération": [fmt(r["N_pf"], 0), fmt(r["rn_pf"], 0), fmt(r["bpa_pf"]), fmt(r["total"], 0),
                                   fmt(r["cp_tot"], 0), fmt(r["aut_pf"] * 100) + " %", fmt(r["end_pf"] * 100, 0) + " %",
                                   fmt(r["det_acq"] * 100) + " %"],
    })
    st.dataframe(tableau, hide_index=True, use_container_width=True)
    st.caption("Consolidation simplifiée par intégration globale, sans réévaluation des actifs de la cible. "
               "Les frais de transaction sont comptabilisés en charges et exclus du résultat récurrent.")

    # ---------- 4. RÉGLEMENTATION ----------
    controles = [
        (p["pct"] > 0.5, "La part acquise dépasse 50 % : la consolidation par intégration globale est cohérente."),
        (r["relution"] >= 0, "L'opération est relutive pour le bénéfice par action."),
        (r["end_pf"] <= 1.5, f"L'endettement du groupe après opération ({fmt(r['end_pf'] * 100, 0)} %) reste inférieur à 150 % (seuil d'analyse)."),
    ]
    if r["couv"] is not None:
        controles.append((r["couv"] >= 2.5, f"La couverture des intérêts du groupe ({fmt(r['couv'])} x) reste supérieure à 2,5 (seuil d'analyse)."))
    reglementation.afficher("fa", controles)
    st.caption("Une notification au Conseil de la concurrence est requise si les seuils de la loi 104-12 sont atteints : "
               "ils dépendent du chiffre d'affaires, absent de l'état de synthèse de ce modèle.")

    # ---------- AVIS ET DOCUMENTS ----------
    d = dict(acq=A["nom"], cible=T["nom"], pct=p["pct"], prime=p["prime"], cash=p["cash"],
             tableau=tableau, per_s=per_s, **r)
    afficher_avis(calculer("fa", d))

    st.subheader("Documents à télécharger")
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    b1, b2 = st.columns(2)
    b1.download_button("Communiqué de presse (Word)", communique_fa(d), file_name="communique_fa.docx", mime=mime)
    b2.download_button("Note d'opération (Word)", note_fa(d), file_name="note_fa.docx", mime=mime)

    st.subheader("Projet de communiqué")
    st.markdown(
        f"**{A['nom']} annonce l'acquisition de {fmt(p['pct'] * 100, 0)} % de {T['nom']}.**\n\n"
        f"Le prix d'acquisition s'élève à {fmt(r['prix'], 0)} MAD, soit {fmt(r['prix_action'])} MAD par action, avec "
        f"une prime de contrôle de {fmt(prime_)} %. L'opération est financée à {fmt(cash_, 0)} % en numéraire et à "
        f"{fmt(100 - cash_, 0)} % par l'émission de {fmt(r['n_new'], 0)} actions nouvelles. Elle est "
        f"{'relutive' if r['relution'] >= 0 else 'dilutive'} de {fmt(abs(r['relution']) * 100)} % pour le bénéfice par action "
        f"et génère un écart d'acquisition de {fmt(r['goodwill'], 0)} MAD."
    )