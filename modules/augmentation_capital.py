import streamlit as st
import pandas as pd
from documents.generateur import communique_augmentation, note_augmentation
from modules import reglementation, etats_synthese
from documents.avis import calculer, afficher_avis


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def afficher():
    st.title("Augmentation de capital en numéraire avec DPS")

    etats = etats_synthese.courant()
    if etats is None:
        st.info("Chargez d'abord l'état de synthèse dans la section « États de synthèse ».")
        return
    e, info = etats["N"], etats["info"]
    emetteur = str(info["Dénomination"])
    N = int(info["Nombre d'actions"])
    vn = float(info["Valeur nominale (MAD)"])
    cp, rn, tp = float(e["cp"]), float(e["rn"]), float(e["total_passif"])
    cours = info.get("Cours de référence (MAD)")
    if pd.isna(cours):
        P0, base = cp / N, "valeur comptable par action (aucun cours fourni)"
    else:
        P0, base = float(cours), "cours de référence"
    autonomie = cp / tp

    st.subheader("Données issues de l'état de synthèse")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Actions existantes", fmt(N, 0))
    a2.metric("Capitaux propres (MAD)", fmt(cp, 0))
    a3.metric("Résultat net (MAD)", fmt(rn, 0))
    a4.metric("Autonomie financière", fmt(autonomie * 100) + " %")
    st.caption(f"Prix de référence utilisé : {fmt(P0)} MAD ({base}).")

    # ---------- CHOIX DE STRUCTURATION ----------
    st.subheader("Objectifs de l'opération")
    p1, p2 = st.columns(2)
    cible = p1.number_input("Ratio d'autonomie financière visé (%)", min_value=1.0, max_value=99.0, value=None)
    decote_c = p2.number_input("Décote d'émission visée (%)", min_value=0.0, max_value=50.0, value=None)
    if cible is None or decote_c is None:
        st.info("Indiquez l'objectif de ratio et la décote : la plateforme calcule le reste.")
        return
    t = cible / 100
    if autonomie >= t:
        st.success("L'objectif d'autonomie financière est déjà atteint : aucune augmentation de capital nécessaire.")
        return

    # ---------- 2. CALCULS ----------
    besoin = (t * tp - cp) / (1 - t)             # montant à lever pour atteindre le ratio visé
    Pe = P0 * (1 - decote_c / 100)
    if Pe < vn:
        st.error("Le prix d'émission calculé est inférieur à la valeur nominale : réduisez la décote.")
        return
    b = max(1, round(N * Pe / besoin))
    n = N // b                                   # parité simple : 1 action nouvelle pour b anciennes
    parite = f"1 action nouvelle pour {b} ancienne(s)"
    montant = n * Pe
    aug_nominale = n * vn
    prime = n * (Pe - vn)
    prix_ex = (N * P0 + n * Pe) / (N + n)
    dps = P0 - prix_ex
    decote = (P0 - Pe) / P0
    dilution = n / (N + n)
    bpa_av, bpa_ap = rn / N, rn / (N + n)
    vca_av, vca_ap = cp / N, (cp + montant) / (N + n)
    autonomie_ap = (cp + montant) / (tp + montant)

    # ---------- 3. RÉSULTATS ----------
    st.subheader("Opération calculée")
    st.info(f"Parité de souscription : {parite}")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Montant levé (MAD)", fmt(montant, 0))
    k2.metric("Actions nouvelles", fmt(n, 0))
    k3.metric("Prix d'émission", fmt(Pe) + " MAD")
    k4.metric("Autonomie après opération", fmt(autonomie_ap * 100) + " %")
    k5, k6, k7 = st.columns(3)
    k5.metric("Valeur théorique du DPS", fmt(dps) + " MAD")
    k6.metric("Cours théorique ex-droit", fmt(prix_ex) + " MAD")
    k7.metric("Dilution", fmt(dilution * 100) + " %")

    tableau = pd.DataFrame({
        "Indicateur": ["Nombre d'actions", "Capitalisation (MAD)", "Capitaux propres (MAD)",
                       "Valeur comptable par action (MAD)", "BPA à résultat constant (MAD)",
                       "Autonomie financière"],
        "Avant": [fmt(N, 0), fmt(N * P0, 0), fmt(cp, 0), fmt(vca_av), fmt(bpa_av), fmt(autonomie * 100) + " %"],
        "Après": [fmt(N + n, 0), fmt(prix_ex * (N + n), 0), fmt(cp + montant, 0), fmt(vca_ap), fmt(bpa_ap),
                  fmt(autonomie_ap * 100) + " %"],
    })
    st.dataframe(tableau, hide_index=True, use_container_width=True)
    st.caption(f"Décote : {fmt(decote * 100)} %  |  Augmentation du capital social : {fmt(aug_nominale, 0)} MAD  |  "
               f"Prime d'émission : {fmt(prime, 0)} MAD")

    # ---------- 4. ACTIONNAIRE TYPE ----------
    st.subheader("Actionnaire type (1 % du capital)")
    k = N * 0.01
    nouvelles = k * n / N
    compare = pd.DataFrame({
        "": ["Participation avant", "Participation après", "Décaissement (MAD)",
             "Produit de cession des DPS (MAD)", "Patrimoine après opération (MAD)"],
        "Il souscrit": [f"{fmt(k / N * 100, 4)} %", f"{fmt((k + nouvelles) / (N + n) * 100, 4)} %",
                        fmt(nouvelles * Pe), "0", fmt((k + nouvelles) * prix_ex)],
        "Il vend ses DPS": [f"{fmt(k / N * 100, 4)} %", f"{fmt(k / (N + n) * 100, 4)} %",
                            "0", fmt(k * dps), fmt(k * prix_ex + k * dps)],
    })
    st.dataframe(compare, hide_index=True, use_container_width=True)

    # ---------- RÉGLEMENTATION ----------
    st.subheader("Calendrier de souscription")
    dc1, dc2 = st.columns(2)
    debut = dc1.date_input("Ouverture de la souscription", value=None, format="DD/MM/YYYY")
    fin = dc2.date_input("Clôture de la souscription", value=None, format="DD/MM/YYYY")
    controles = [
        (Pe >= vn, f"Le prix d'émission ({fmt(Pe)} MAD) n'est pas inférieur à la valeur nominale ({fmt(vn)} MAD)."),
        (autonomie_ap >= t * 0.98, f"L'autonomie financière après opération ({fmt(autonomie_ap * 100)} %) est proche de l'objectif."),
    ]
    if debut and fin:
        duree = (fin - debut).days + 1
        controles.append((duree >= 20, f"Délai de souscription de {duree} jours (minimum de 20 jours pour exercer le DPS, à vérifier dans la loi 17-95)."))
    else:
        st.info("Saisissez les dates de souscription pour contrôler le délai minimum.")
    reglementation.afficher("augmentation", controles)

    # ---------- AVIS ET DOCUMENTS ----------
    d = dict(emetteur=emetteur, N=N, n=n, P0=P0, Pe=Pe, vn=vn, parite=parite, montant=montant,
             aug_nominale=aug_nominale, prime=prime, prix_ex=prix_ex, dps=dps, decote=decote,
             dilution=dilution, tableau=tableau, compare=compare,
             aut_av=autonomie, aut_ap=autonomie_ap, cible=t, bpa_av=bpa_av)
    afficher_avis(calculer("augmentation", d))

    st.subheader("Documents à télécharger")
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    b1, b2 = st.columns(2)
    b1.download_button("Communiqué de presse (Word)", communique_augmentation(d),
                       file_name="communique_augmentation_capital.docx", mime=mime)
    b2.download_button("Note d'opération (Word)", note_augmentation(d),
                       file_name="note_augmentation_capital.docx", mime=mime)

    st.subheader("Projet de communiqué")
    st.markdown(
        f"**{emetteur} annonce le lancement d'une augmentation de capital en numéraire avec maintien "
        f"du droit préférentiel de souscription.**\n\n"
        f"L'opération porte sur l'émission de {fmt(n, 0)} actions nouvelles au prix unitaire de "
        f"{fmt(Pe)} MAD, soit une levée de fonds de {fmt(montant, 0)} MAD, à raison de {parite}. "
        f"Le prix d'émission fait ressortir une décote de {fmt(decote * 100)} % par rapport au prix de "
        f"référence de {fmt(P0)} MAD. La valeur théorique du droit préférentiel de souscription ressort "
        f"à {fmt(dps)} MAD et le cours théorique après détachement à {fmt(prix_ex)} MAD. L'opération "
        f"porte l'autonomie financière de {fmt(autonomie * 100)} % à {fmt(autonomie_ap * 100)} % et entraîne "
        f"une dilution de {fmt(dilution * 100)} % pour les actionnaires qui ne souscrivent pas."
    )