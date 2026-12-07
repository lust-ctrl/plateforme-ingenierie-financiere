import pandas as pd
import streamlit as st
from documents.generateur import communique_ipo, note_ipo
from modules import reglementation, etats_synthese
from documents.avis import calculer, afficher_avis


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def calcul_ipo(N, vn, cp, tp, dettes, rn, ebe, per_s, mult_s, decote, flot, prim, frais, gs):
    vals = {}
    if per_s:
        vals["Multiple de résultat (PER sectoriel)"] = per_s * rn
    if mult_s and ebe:
        vals["Multiple d'EBE (VE/EBE sectoriel, dettes déduites)"] = mult_s * ebe - dettes
    if not vals:
        return None
    v_ref = sum(vals.values()) / len(vals)
    p_ref = v_ref / N
    prix = p_ref * (1 - decote)
    X = round(flot * N / (1 - flot * prim))        # actions offertes pour atteindre le flottant visé
    n_new = round(prim * X)
    n_cess = X - n_new
    brut = X * prix
    prim_brut = n_new * prix
    frais_mad = frais * brut
    net = prim_brut - frais_mad
    cp_ap = cp + net
    return dict(vals=vals, v_ref=v_ref, p_ref=p_ref, prix=prix, X=X, n_new=n_new, n_cess=n_cess,
                brut=brut, prim_brut=prim_brut, cess_brut=n_cess * prix, frais_mad=frais_mad, net=net,
                N_ap=N + n_new, cap_pre=prix * N, cap_post=prix * (N + n_new),
                flottant=X / (N + n_new), existants=(N - n_cess) / (N + n_new),
                dilution=n_new / (N + n_new), bpa_av=rn / N, bpa_ap=rn / (N + n_new),
                per_impl=prix / (rn / N), ve_ebe_impl=(prix * N + dettes) / ebe if ebe else None,
                cp_ap=cp_ap, aut_ap=cp_ap / (tp + net), end_ap=dettes / cp_ap,
                aug_nominale=n_new * vn, prime=n_new * (prix - vn),
                max_offre=X * (1 + gs), brut_max=X * (1 + gs) * prix)


def afficher():
    st.title("Introduction en bourse (IPO)")

    etats = etats_synthese.courant()
    if etats is None:
        st.info("Chargez d'abord l'état de synthèse dans la section « États de synthèse ».")
        return
    e, info = etats["N"], etats["info"]
    emetteur = str(info["Dénomination"])
    N = int(info["Nombre d'actions"])
    vn = float(info["Valeur nominale (MAD)"])
    cp, tp, dettes, rn = (float(e[k]) for k in ("cp", "total_passif", "dettes_fin", "rn"))
    rex = None if pd.isna(e.get("rex")) else float(e["rex"])
    dot = None if pd.isna(e.get("dotations")) else float(e["dotations"])
    ebe = rex + dot if rex is not None and dot is not None else None

    if str(info.get("Société cotée (Oui/Non)", "")).strip().lower().startswith("o"):
        st.warning("Cette société est déjà cotée : une introduction en bourse n'a pas de sens. "
                   "Envisagez plutôt une augmentation de capital.")
        return

    # ---------- 1. DONNÉES DE L'ÉTAT DE SYNTHÈSE ----------
    st.subheader("Données issues de l'état de synthèse")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Résultat net (MAD)", fmt(rn, 0))
    a2.metric("EBE (MAD)", "n.d." if ebe is None else fmt(ebe, 0))
    a3.metric("Dettes de financement (MAD)", fmt(dettes, 0))
    a4.metric("Autonomie financière", fmt(cp / tp * 100) + " %")
    st.caption("La trésorerie n'étant pas dans le modèle, les dettes de financement servent de dette nette.")

    # ---------- 2. PARAMÈTRES ----------
    st.subheader("Multiples du secteur (données de marché)")
    m1, m2 = st.columns(2)
    per_s = m1.number_input("PER médian du secteur", min_value=0.1, value=None, step=0.5)
    mult_s = m2.number_input("Multiple VE/EBE médian du secteur", min_value=0.1, value=None, step=0.5)
    st.subheader("Structure de l'offre")
    o1, o2, o3 = st.columns(3)
    decote_ = o1.number_input("Décote d'introduction (%)", min_value=0.0, max_value=60.0, value=None)
    flot_ = o2.number_input("Flottant visé (% du capital)", min_value=1.0, max_value=60.0, value=None)
    prim_ = o3.number_input("Part de l'offre en actions nouvelles (%)", min_value=0.0, max_value=100.0, value=None)
    o4, o5 = st.columns(2)
    frais_ = o4.number_input("Frais d'introduction (% du produit brut)", min_value=0.0, value=None, step=0.1)
    gs_ = o5.number_input("Option de surallocation (% de l'offre, 0 si aucune)", min_value=0.0, max_value=15.0, value=None)
    if None in (decote_, flot_, prim_, frais_, gs_) or (per_s is None and mult_s is None):
        st.info("Renseignez au moins un multiple du secteur et tous les paramètres de l'offre.")
        return
    if rn <= 0 and per_s is not None:
        st.warning("Résultat net négatif : la méthode PER est ignorée.")
        per_s = None
    r = calcul_ipo(N, vn, cp, tp, dettes, rn, ebe, per_s, mult_s, decote_ / 100, flot_ / 100,
                   prim_ / 100, frais_ / 100, gs_ / 100)
    if r is None:
        st.error("Aucune méthode de valorisation exploitable : indiquez le multiple VE/EBE (EBE requis) ou le PER.")
        return
    if r["prix"] < vn:
        st.error("Le prix d'offre calculé est inférieur à la valeur nominale : réduisez la décote.")
        return

    # ---------- 3. RÉSULTATS ----------
    st.subheader("Opération calculée")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Prix d'offre par action", fmt(r["prix"]) + " MAD")
    k2.metric("Valeur de référence (capitaux propres)", fmt(r["v_ref"], 0))
    k3.metric("Capitalisation après introduction", fmt(r["cap_post"], 0))
    k4.metric("Produit brut de l'offre (MAD)", fmt(r["brut"], 0))
    k5, k6, k7, k8 = st.columns(4)
    k5.metric("Actions offertes", fmt(r["X"], 0))
    k6.metric("Flottant", fmt(r["flottant"] * 100) + " %")
    k7.metric("Produit net pour la société (MAD)", fmt(r["net"], 0))
    k8.metric("PER implicite", fmt(r["per_impl"]))

    st.subheader("Valorisation")
    lignes = [{"Méthode": k, "Capitaux propres (MAD)": fmt(v, 0), "Par action (MAD)": fmt(v / N)} for k, v in r["vals"].items()]
    lignes.append({"Méthode": "Valeur de référence retenue (moyenne)", "Capitaux propres (MAD)": fmt(r["v_ref"], 0),
                   "Par action (MAD)": fmt(r["p_ref"])})
    lignes.append({"Méthode": "Pour comparaison : valeur comptable", "Capitaux propres (MAD)": fmt(cp, 0),
                   "Par action (MAD)": fmt(cp / N)})
    st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True)

    st.subheader("Composition de l'offre")
    offre = pd.DataFrame({
        "Élément": ["Actions nouvelles", "Actions cédées par les actionnaires actuels", "Total offert",
                    "Taille maximale avec option de surallocation", "Produit brut (MAD)", "Dont produit de la société",
                    "Dont produit des cédants", "Frais d'introduction (MAD)", "Produit net pour la société (MAD)"],
        "Valeur": [fmt(r["n_new"], 0), fmt(r["n_cess"], 0), fmt(r["X"], 0), fmt(r["max_offre"], 0),
                   fmt(r["brut"], 0), fmt(r["prim_brut"], 0), fmt(r["cess_brut"], 0),
                   fmt(r["frais_mad"], 0), fmt(r["net"], 0)],
    })
    st.dataframe(offre, hide_index=True, use_container_width=True)
    st.caption(f"Augmentation du capital social : {fmt(r['aug_nominale'], 0)} MAD  |  "
               f"Prime d'émission : {fmt(r['prime'], 0)} MAD  |  Produit brut maximal avec surallocation : {fmt(r['brut_max'], 0)} MAD")

    st.subheader("Avant et après l'introduction")
    tableau = pd.DataFrame({
        "Indicateur": ["Nombre d'actions", "Capitaux propres (MAD)", "Autonomie financière", "Endettement (dettes / CP)",
                       "BPA (MAD)", "Part détenue par les actionnaires actuels"],
        "Avant": [fmt(N, 0), fmt(cp, 0), fmt(cp / tp * 100) + " %", fmt(dettes / cp * 100, 0) + " %", fmt(r["bpa_av"]), "100 %"],
        "Après": [fmt(r["N_ap"], 0), fmt(r["cp_ap"], 0), fmt(r["aut_ap"] * 100) + " %", fmt(r["end_ap"] * 100, 0) + " %",
                  fmt(r["bpa_ap"]), fmt(r["existants"] * 100) + " %"],
    })
    st.dataframe(tableau, hide_index=True, use_container_width=True)

    # ---------- 4. RÉGLEMENTATION ----------
    controles = [
        (r["prix"] >= vn, f"Le prix d'offre ({fmt(r['prix'])} MAD) n'est pas inférieur à la valeur nominale ({fmt(vn)} MAD)."),
        (decote_ <= 25, f"La décote d'introduction ({fmt(decote_)} %) reste inférieure à 25 % (seuil d'analyse)."),
        (frais_ <= 5, f"Les frais d'introduction ({fmt(frais_)} %) restent inférieurs à 5 % du produit brut (seuil d'analyse)."),
        (r["n_new"] > 0, "L'offre comporte des actions nouvelles : une augmentation de capital doit être autorisée par l'assemblée."),
    ]
    reglementation.afficher("ipo", controles)
    st.caption("Les conditions d'admission à la cote (flottant minimum, nombre d'actionnaires) sont à vérifier dans le règlement de la Bourse.")

    # ---------- AVIS ET DOCUMENTS ----------
    d = dict(emetteur=emetteur, N=N, vn=vn, tableau=tableau, decote=decote_ / 100, per_s=per_s, **r)
    afficher_avis(calculer("ipo", d))

    st.subheader("Documents à télécharger")
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    b1, b2 = st.columns(2)
    b1.download_button("Communiqué de presse (Word)", communique_ipo(d),
                       file_name="communique_ipo.docx", mime=mime)
    b2.download_button("Note d'opération (Word)", note_ipo(d),
                       file_name="note_ipo.docx", mime=mime)

    st.subheader("Projet de communiqué")
    st.markdown(
        f"**{emetteur} annonce son introduction en Bourse.**\n\n"
        f"L'offre porte sur {fmt(r['X'], 0)} actions au prix de {fmt(r['prix'])} MAD, soit un produit brut de "
        f"{fmt(r['brut'], 0)} MAD, dont {fmt(r['n_new'], 0)} actions nouvelles et {fmt(r['n_cess'], 0)} actions cédées. "
        f"Le prix fait ressortir une décote de {fmt(decote_)} % sur la valeur de référence de {fmt(r['p_ref'])} MAD "
        f"par action et un PER implicite de {fmt(r['per_impl'])}. Le flottant atteint {fmt(r['flottant'] * 100)} % du capital, "
        f"pour une capitalisation de {fmt(r['cap_post'], 0)} MAD après l'opération."
    )