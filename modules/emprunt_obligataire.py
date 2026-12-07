import streamlit as st
import pandas as pd
from documents.generateur import communique_obligataire, note_obligataire
from modules import reglementation, etats_synthese
from documents.avis import calculer, afficher_avis

VN = 100_000.0   # valeur nominale des titres : hypothèse de structuration, conforme à l'usage du marché


def fmt(x, d=2):
    """Format français : 1 234 567,89"""
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def echeancier(N, c, n, f, mode, prime):
    T = int(n * f)
    r = c / f
    cap = N
    annuite = N * r / (1 - (1 + r) ** -T) if r > 0 else N / T
    lignes = []
    for k in range(1, T + 1):
        interet = cap * r
        if mode == "In fine":
            amort = N if k == T else 0.0
        elif mode == "Amortissement constant":
            amort = N / T
        else:  # annuité constante
            amort = annuite - interet
        p = amort * prime
        flux = interet + amort + p
        lignes.append({"Période": k, "Année": k / f, "Capital début": cap, "Intérêt": interet,
                       "Amortissement": amort, "Prime de remb.": p, "Flux total": flux,
                       "Capital fin": max(cap - amort, 0.0)})
        cap -= amort
    return pd.DataFrame(lignes)


def valeur(df, y, f):
    return sum(fl / (1 + y / f) ** k for k, fl in zip(df["Période"], df["Flux total"]))


def taux_actuariel(investi, df, f):
    lo, hi = -0.5, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        van = investi - sum(fl / (1 + mid) ** k for k, fl in zip(df["Période"], df["Flux total"]))
        lo, hi = (lo, mid) if van > 0 else (mid, hi)
    return (1 + mid) ** f - 1


def afficher():
    st.title("Emprunt obligataire")

    etats = etats_synthese.courant()
    if etats is None:
        st.info("Chargez d'abord l'état de synthèse dans la section « États de synthèse ».")
        return
    e, info = etats["N"], etats["info"]
    emetteur = str(info["Dénomination"])
    cp, tp, dettes, rn = (float(e[k]) for k in ("cp", "total_passif", "dettes_fin", "rn"))
    rex = None if pd.isna(e.get("rex")) else float(e["rex"])
    chf = None if pd.isna(e.get("ch_fin")) else float(e["ch_fin"])

    # ---------- 1. DONNÉES DE L'ÉTAT DE SYNTHÈSE ----------
    st.subheader("Situation de l'émetteur (état de synthèse)")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Dettes de financement (MAD)", fmt(dettes, 0))
    a2.metric("Endettement actuel", fmt(dettes / cp * 100, 0) + " %")
    a3.metric("Autonomie financière", fmt(cp / tp * 100) + " %")
    a4.metric("Couverture des intérêts", "n.d." if not (rex and chf) else fmt(rex / chf) + " x")

    if chf and dettes > 0:
        c = chf / dettes
        st.caption(f"Taux facial retenu : coût moyen actuel de la dette, soit {fmt(c * 100)} % "
                   f"(charges financières ÷ dettes de financement).")
    else:
        c_ = st.number_input("Taux facial (%) : charges financières absentes du fichier", min_value=0.0, value=None, step=0.05)
        if c_ is None:
            st.info("Indiquez le taux facial, ou complétez les charges financières dans l'état de synthèse.")
            return
        c = c_ / 100

    # ---------- 2. CHOIX DE STRUCTURATION ----------
    st.subheader("Paramètres de structuration")
    p1, p2, p3 = st.columns(3)
    cible = p1.number_input("Endettement visé (dettes / capitaux propres, %)", min_value=1.0, value=None)
    n = p2.number_input("Durée (ans)", min_value=1, value=None, step=1)
    f = p3.selectbox("Coupons par an", [1, 2, 4], index=None, placeholder="Choisir",
                     format_func=lambda x: {1: "1 (annuel)", 2: "2 (semestriel)", 4: "4 (trimestriel)"}[x])
    q1, q2, q3 = st.columns(3)
    mode = q1.selectbox("Mode d'amortissement", ["In fine", "Amortissement constant", "Annuité constante"],
                        index=None, placeholder="Choisir")
    frais_ = q2.number_input("Frais d'émission (% du montant)", min_value=0.0, value=None, step=0.05)
    y_ = q3.number_input("Taux de marché (%)", min_value=0.0, value=None, step=0.05)
    if None in (cible, n, f, mode, frais_, y_):
        st.info("Renseignez les paramètres de structuration : la plateforme calcule le montant et l'échéancier.")
        return
    frais, y = frais_ / 100, y_ / 100
    pe, prime = 1.0, 0.0                       # émission au pair, sans prime de remboursement
    st.caption("Hypothèses fixes : émission au pair (100 % du nominal), sans prime de remboursement, "
               f"valeur nominale des titres de {fmt(VN, 0)} MAD.")

    capacite = cible / 100 * cp - dettes
    if capacite < VN:
        st.warning(f"Capacité d'endettement insuffisante à {fmt(cible, 0)} % : aucune émission possible. "
                   f"Relevez l'endettement visé ou envisagez une augmentation de capital.")
        return
    nb_titres = int(capacite // VN)
    N = nb_titres * VN
    vn = VN

    # ---------- 3. CALCULS ----------
    df = echeancier(N, c, int(n), int(f), mode, prime)
    recu = N * pe
    net = recu - N * frais
    tra = taux_actuariel(recu, df, f)
    tre = taux_actuariel(net, df, f)
    vp = valeur(df, y, f)
    dur = sum((k / f) * fl / (1 + y / f) ** k for k, fl in zip(df["Période"], df["Flux total"])) / vp
    dm = dur / (1 + y / f)
    conv = sum(fl * k * (k + 1) / (1 + y / f) ** (k + 2) for k, fl in zip(df["Période"], df["Flux total"])) / vp / f ** 2
    interets = df["Intérêt"].sum()
    interet_annuel = N * c

    # ---------- 4. RÉSULTATS ----------
    st.subheader("Émission calculée")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Montant à émettre (MAD)", fmt(N, 0))
    k2.metric("Nombre de titres", fmt(nb_titres, 0))
    k3.metric("Rendement actuariel (investisseur)", fmt(tra * 100, 3) + " %")
    k4.metric("Coût effectif (émetteur)", fmt(tre * 100, 3) + " %")
    k5, k6, k7, k8 = st.columns(4)
    k5.metric("Duration (Macaulay)", fmt(dur) + " ans")
    k6.metric("Sensibilité", fmt(dm))
    k7.metric("Convexité", fmt(conv))
    k8.metric("Total des intérêts (MAD)", fmt(interets, 0))

    st.subheader("Effet sur la situation financière")
    end_ap = (dettes + N) / cp
    aut_ap = cp / (tp + N)
    couv_ap = None if not (rex and chf) else rex / (chf + interet_annuel)
    avant_apres = pd.DataFrame({
        "Ratio": ["Endettement (dettes / capitaux propres)", "Autonomie financière", "Couverture des intérêts (x)"],
        "Avant": [fmt(dettes / cp * 100, 0) + " %", fmt(cp / tp * 100) + " %", "n.d." if not (rex and chf) else fmt(rex / chf)],
        "Après": [fmt(end_ap * 100, 0) + " %", fmt(aut_ap * 100) + " %", "n.d." if couv_ap is None else fmt(couv_ap)],
    })
    st.dataframe(avant_apres, hide_index=True, use_container_width=True)

    # ---------- 5. SCÉNARIOS DE TAUX ----------
    st.subheader("Scénarios de taux")
    chocs = [-0.01, -0.005, 0.0, 0.005, 0.01]
    scen = pd.DataFrame({
        "Choc (pb)": [int(ch * 10000) for ch in chocs],
        "Taux de marché (%)": [fmt((y + ch) * 100) for ch in chocs],
        "Prix (% du nominal)": [fmt(valeur(df, max(y + ch, 0), f) / N * 100) for ch in chocs],
        "Variation vs base (%)": [fmt((valeur(df, max(y + ch, 0), f) / vp - 1) * 100) for ch in chocs],
    })
    st.dataframe(scen, hide_index=True, use_container_width=True)
    courbe = pd.DataFrame({"Taux de marché (%)": [i / 10 for i in range(0, int(y * 2000) + 21)]})
    courbe["Prix (% du nominal)"] = [valeur(df, t / 100, f) / N * 100 for t in courbe["Taux de marché (%)"]]
    st.line_chart(courbe, x="Taux de marché (%)", y="Prix (% du nominal)")

    # ---------- 6. TABLEAU D'AMORTISSEMENT ----------
    st.subheader("Tableau d'amortissement")
    aff = df.copy()
    aff["Année"] = aff["Année"].map(lambda v: fmt(v))
    for col in ["Capital début", "Intérêt", "Amortissement", "Prime de remb.", "Flux total", "Capital fin"]:
        aff[col] = aff[col].map(lambda v: fmt(v, 0))
    st.dataframe(aff, hide_index=True, use_container_width=True)

    # ---------- 7. RÉGLEMENTATION ----------
    controles = [
        (abs((N / vn) - round(N / vn)) < 1e-9, f"Le montant émis correspond à un nombre entier de titres ({fmt(nb_titres, 0)})."),
        (frais < 0.01, f"Les frais d'émission ({fmt(frais * 100)} %) restent inférieurs à 1 % du montant."),
        (aut_ap >= 0.25, f"L'autonomie financière après émission ({fmt(aut_ap * 100)} %) reste supérieure à 25 % (seuil d'analyse)."),
    ]
    if couv_ap is not None:
        controles.append((couv_ap >= 2.5, f"La couverture des intérêts après émission ({fmt(couv_ap)} x) reste supérieure à 2,5 (seuil d'analyse)."))
    reglementation.afficher("emprunt", controles)

    # ---------- AVIS ET DOCUMENTS ----------
    d = dict(emetteur=emetteur, N=N, vn=vn, c=c, n=int(n), f=int(f), mode=mode, pe=pe,
             prime=prime, frais=frais, y=y, tra=tra, tre=tre, vp_pct=vp / N * 100, dur=dur,
             dm=dm, conv=conv, interets=interets, scen=scen, echeancier=aff,
             aut_ap=aut_ap, end_ap=end_ap, couv_ap=couv_ap)
    afficher_avis(calculer("emprunt", d))

    st.subheader("Documents à télécharger")
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    b1, b2 = st.columns(2)
    b1.download_button("Communiqué de presse (Word)", communique_obligataire(d),
                       file_name="communique_emprunt_obligataire.docx", mime=mime)
    b2.download_button("Note d'information (Word)", note_obligataire(d),
                       file_name="note_emprunt_obligataire.docx", mime=mime)
    st.subheader("Projet de communiqué")
    st.markdown(
        f"**{emetteur} annonce le lancement d'un emprunt obligataire de {fmt(N, 0)} MAD.**\n\n"
        f"L'émission porte sur {fmt(nb_titres, 0)} titres d'une valeur nominale de {fmt(vn, 0)} MAD, "
        f"émis au pair, d'une durée de {int(n)} ans, avec un coupon de {fmt(c * 100)} % versé "
        f"{'annuellement' if f == 1 else 'semestriellement' if f == 2 else 'trimestriellement'}. "
        f"Le remboursement s'effectue en mode « {mode.lower()} ». Le rendement actuariel offert aux "
        f"souscripteurs ressort à {fmt(tra * 100, 3)} %, tandis que le coût effectif supporté par "
        f"l'émetteur, frais inclus, est de {fmt(tre * 100, 3)} %. L'opération porte l'endettement de "
        f"{fmt(dettes / cp * 100, 0)} % à {fmt(end_ap * 100, 0)} % des capitaux propres. Au taux de marché de "
        f"{fmt(y * 100)} %, la valeur du titre s'établit à {fmt(vp / N * 100)} % du nominal, pour une "
        f"duration de {fmt(dur)} ans."
    )