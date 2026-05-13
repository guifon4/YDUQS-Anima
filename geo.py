import pandas as pd
import streamlit as st
import pydeck as pdk

def render_geo():

    bases = {
        "EAD": "ead_final.xlsx",
        "Presencial": "presencial_final.xlsx",
        "Medicina": "presencial_medicina_final.xlsx"
    }

    cores = {
        "Ânima": [74, 32, 113, 180],
        "YDUQS": [15, 175, 190, 180],
        "Cogna": [255, 190, 0, 180],
        "Vitru": [255, 120, 0, 180],
        "Afya": [120, 120, 120, 180],
        "Cruzeiro do Sul": [30, 80, 160, 180],
        "Ser Educacional": [0, 120, 80, 180],
        "Outros": [170, 170, 170, 120]
    }

    modalidade = st.sidebar.selectbox(
    "Modalidade",
    list(bases.keys()),
    key="geo_modalidade"
    )
    arquivo = bases[modalidade]

    players = list(cores.keys())

    redes_visualizar = st.sidebar.multiselect(
    "Redes exibidas",
    players,
    default=["Ânima", "YDUQS"],
    key="geo_redes"
    )

    escala = st.sidebar.slider(
    "Escala das bolhas",
    min_value=500,
    max_value=5000,
    value=1000,
    step=100,
    key="geo_escala"
    )

    st.sidebar.markdown("### Filtro de alunos")

    min_alunos = st.sidebar.number_input(
    "Mínimo de alunos",
    min_value=0,
    value=0,
    step=100,
    key="geo_min_alunos"
    )

    max_alunos = st.sidebar.number_input(
    "Máximo de alunos",
    min_value=0,
    value=95000,
    step=5000,
    key="geo_max_alunos"
    )

    mostrar_overlap = st.sidebar.checkbox(
    "Separar bolhas lateralmente",
    value=True,
    key="geo_overlap"
    )

    if len(redes_visualizar) == 0:
        st.warning("Selecione pelo menos uma rede.")
        st.stop()

    base = pd.read_excel(arquivo)
    base.columns = base.columns.str.strip()

    base = base[base["REDE_MAE"].isin(redes_visualizar)].copy()

    df = (
        base.groupby(["MICROREGIAO", "REDE_MAE"], as_index=False)["alunos"]
        .sum()
    )

    df = df[
        (df["alunos"] >= min_alunos)
        & (df["alunos"] <= max_alunos)
    ].copy()

    coords = pd.read_excel("coordenadas_microregioes.xlsx")
    coords.columns = coords.columns.str.strip()

    df = df.merge(
        coords[["MICROREGIAO", "lat", "lon"]],
        on="MICROREGIAO",
        how="left"
    )

    df = df.dropna(subset=["lat", "lon"]).copy()

    if mostrar_overlap:
        deslocamentos = {
            rede: (i - (len(redes_visualizar) - 1) / 2) * 0.12
            for i, rede in enumerate(redes_visualizar)
        }

        df["lon_plot"] = df.apply(
            lambda r: r["lon"] + deslocamentos.get(r["REDE_MAE"], 0),
            axis=1
        )
    else:
        df["lon_plot"] = df["lon"]

    df["cor"] = df["REDE_MAE"].map(cores)
    df["raio"] = (df["alunos"] ** 0.5) * escala

    st.markdown("---")

    cols = st.columns(len(redes_visualizar))

    for col, rede in zip(cols, redes_visualizar):
        total = df[df["REDE_MAE"] == rede]["alunos"].sum()
        col.metric(f"Alunos {rede}", f"{total:,.0f}")

    st.metric("Microregiões exibidas", df["MICROREGIAO"].nunique())

    st.markdown("### Legenda")

    leg_cols = st.columns(len(redes_visualizar))

    for col, rede in zip(leg_cols, redes_visualizar):
        rgb = cores[rede][:3]
        cor_css = f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})"
        col.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:8px;">
                <div style="
                    width:14px;
                    height:14px;
                    border-radius:50%;
                    background-color:{cor_css};
                "></div>
                <span>{rede}</span>
            </div>
            """,
            unsafe_allow_html=True
        )

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lon_plot, lat]",
        get_radius="raio",
        get_fill_color="cor",
        pickable=True,
        auto_highlight=True,
        opacity=0.75,
    )

    view_state = pdk.ViewState(
        longitude=-52,
        latitude=-14,
        zoom=3.4,
        pitch=0,
    )

    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        tooltip={
            "html": """
            <b>{MICROREGIAO}</b><br>
            Rede: {REDE_MAE}<br>
            Alunos: {alunos}
            """,
            "style": {
                "backgroundColor": "white",
                "color": "black"
            }
        },
        map_style="light"
    )

    st.pydeck_chart(deck, height=850)

    st.markdown("---")
    st.subheader("Base do mapa")

    pivot = (
        df.pivot_table(
            index="MICROREGIAO",
            columns="REDE_MAE",
            values="alunos",
            fill_value=0
        )
        .reset_index()
    )

    for rede in redes_visualizar:
        if rede not in pivot.columns:
            pivot[rede] = 0

    pivot["TOTAL"] = pivot[redes_visualizar].sum(axis=1)

    if len(redes_visualizar) >= 2:
        pivot["OVERLAP"] = pivot[redes_visualizar].min(axis=1)

    pivot = pivot.sort_values("TOTAL", ascending=False)

    st.dataframe(pivot, use_container_width=True)