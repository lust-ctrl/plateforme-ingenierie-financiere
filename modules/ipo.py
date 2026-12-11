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
    X = round(flot * N / (1 - flot * prim))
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
