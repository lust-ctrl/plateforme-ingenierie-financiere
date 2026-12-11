"""Graphiques lisibles (Altair), aux couleurs du mode sombre ou clair."""
import altair as alt
import pandas as pd
import streamlit as st


def _pal():
    sombre = st.session_state.get("sombre", True)
    return dict(txt="#EEEAE2" if sombre else "#101826", mut="#A3ACB8" if sombre else "#586271",
                bleu="#6C9BE6" if sombre else "#1F4F94", beige="#D8C8A6" if sombre else "#A08A5E",
                gris="#8A93A0" if sombre else "#7B8594", grille="rgba(160,170,185,0.20)")


def _style(ch, titre=None, h=300):
    p = _pal()
    ch = ch.properties(height=h, background="transparent", title=titre or "")
    return (ch.configure_axis(labelColor=p["mut"], titleColor=p["mut"], gridColor=p["grille"], domainColor=p["grille"],
                              labelFont="Jost", titleFont="Jost", labelFontSize=12, titleFontSize=12)
            .configure_title(color=p["txt"], font="Cormorant Garamond", fontSize=20, anchor="start")
            .configure_legend(labelColor=p["txt"], titleColor=p["mut"], labelFont="Jost", orient="bottom")
            .configure_view(strokeWidth=0))


def montrer(ch, titre=None, h=300):
    st.altair_chart(_style(ch, titre, h), width="stretch", theme=None)


def barres_groupees(df, x, y, serie, titre, fmt_y="~s", h=300):
    p = _pal()
    ch = alt.Chart(df).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X(f"{x}:N", axis=alt.Axis(labelAngle=0), title=None, sort=None),
        xOffset=alt.XOffset(f"{serie}:N"),
        y=alt.Y(f"{y}:Q", title=None, axis=alt.Axis(format=fmt_y)),
        color=alt.Color(f"{serie}:N", scale=alt.Scale(range=[p["gris"], p["bleu"], p["beige"]]), title=None),
        tooltip=[x, serie, alt.Tooltip(f"{y}:Q", format=",.2f")])
    montrer(ch, titre, h)


def barres(df, x, y, titre, fmt_y="~s", couleur=None, h=300, horizontal=False):
    p = _pal()
    c = couleur or p["bleu"]
    if horizontal:
        ch = alt.Chart(df).mark_bar(color=c, cornerRadiusTopRight=3, cornerRadiusBottomRight=3).encode(
            y=alt.Y(f"{x}:N", sort="-x", title=None), x=alt.X(f"{y}:Q", title=None, axis=alt.Axis(format=fmt_y)),
            tooltip=[x, alt.Tooltip(f"{y}:Q", format=",.2f")])
    else:
        ch = alt.Chart(df).mark_bar(color=c, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
            x=alt.X(f"{x}:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y(f"{y}:Q", title=None, axis=alt.Axis(format=fmt_y)),
            tooltip=[x, alt.Tooltip(f"{y}:Q", format=",.2f")])
    montrer(ch, titre, h)


def echeancier(df, titre="Échéancier : intérêts et capital remboursé"):
    p = _pal()
    long = df.melt(id_vars="Année", value_vars=["Intérêt", "Amortissement"], var_name="Composante", value_name="MAD")
    ch = alt.Chart(long).mark_bar().encode(
        x=alt.X("Année:O", title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("MAD:Q", title=None, axis=alt.Axis(format="~s")),
        color=alt.Color("Composante:N", scale=alt.Scale(domain=["Intérêt", "Amortissement"], range=[p["beige"], p["bleu"]]), title=None),
        tooltip=["Année", "Composante", alt.Tooltip("MAD:Q", format=",.0f")])
    montrer(ch, titre)


def courbe(df, x, y, titre, h=280, fmt_y=",.1f"):
    p = _pal()
    ch = alt.Chart(df).mark_line(color=p["bleu"], point=alt.OverlayMarkDef(color=p["beige"], size=70), strokeWidth=3).encode(
        x=alt.X(f"{x}:Q", title=None), y=alt.Y(f"{y}:Q", title=None, scale=alt.Scale(zero=False), axis=alt.Axis(format=fmt_y)),
        tooltip=[alt.Tooltip(f"{x}:Q"), alt.Tooltip(f"{y}:Q", format=",.2f")])
    montrer(ch, titre, h)


def nuage(df, x, y, texte, titre, h=320):
    p = _pal()
    base = alt.Chart(df).encode(x=alt.X(f"{x}:Q", title=None, scale=alt.Scale(zero=False)),
                                y=alt.Y(f"{y}:Q", title=None, scale=alt.Scale(zero=False)))
    pts = base.mark_circle(size=140, color=p["bleu"], opacity=0.85).encode(tooltip=[alt.Tooltip(f"{texte}:N"), x, y])
    montrer(pts, titre, h)
