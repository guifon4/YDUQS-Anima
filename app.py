import pandas as pd
import streamlit as st
from io import BytesIO
import plotly.express as px
from itertools import combinations
from geo import render_geo
import plotly.express as px
from cross_sell import render_cross_sell

st.set_page_config(page_title="Simulador M&A Educação", layout="wide")

st.title("Simulador de M&A no Setor de Educação")
st.caption("Cálculo de HHI, ΔHHI e HHI pós-fusão por microregião")

pagina = st.sidebar.radio(
    "Página",
    [
        "Análise Regulatória",
        "Mapa Geográfico",
        "Overlay & Cross-Sell"
    ]
)

if pagina == "Análise Regulatória":

    players = [
        "Ânima",
        "YDUQS",
        "Vitru",
        "Afya",
        "Cogna",
        "Cruzeiro do Sul",
        "Ser Educacional"
    ]

    bases = {
        "EAD": "ead_final.xlsx",
        "Presencial": "presencial_final.xlsx",
        "Medicina": "presencial_medicina_final.xlsx"
    }

    modalidade = st.sidebar.selectbox(
        "Modalidade",
        list(bases.keys())
    )

    arquivo = bases[modalidade]

    player1 = st.sidebar.selectbox("Player 1", players)
    player2 = st.sidebar.selectbox("Player 2", players, index=1)

    min_alunos = st.sidebar.number_input(
        "Mínimo de alunos por microregião",
        min_value=0,
        value=5000,
        step=1000
    )

    if player1 == player2:
        st.error("Escolha dois players diferentes.")
        st.stop()

    base = pd.read_excel(arquivo)
    base.columns = base.columns.str.strip()



    def simular_fusao(base, player1, player2, min_alunos):
        agg = (
            base.groupby(["MICROREGIAO", "REDE_MAE"], as_index=False)["alunos"]
            .sum()
        )

        agg["TOTAL_REGIAO"] = agg.groupby("MICROREGIAO")["alunos"].transform("sum")
        agg = agg[agg["TOTAL_REGIAO"] >= min_alunos].copy()
        agg["SHARE"] = agg["alunos"] / agg["TOTAL_REGIAO"] * 100

        hhi_atual = (
            agg.groupby("MICROREGIAO")
            .apply(lambda x: pd.Series({
                "TOTAL_REGIAO": x["TOTAL_REGIAO"].iloc[0],
                "HHI_ATUAL": (x["SHARE"] ** 2).sum()
            }))
            .reset_index()
        )

        pivot = agg.pivot_table(
            index="MICROREGIAO",
            columns="REDE_MAE",
            values="SHARE",
            fill_value=0
        ).reset_index()

        for p in [player1, player2]:
            if p not in pivot.columns:
                pivot[p] = 0

        resultado = pivot[["MICROREGIAO", player1, player2]].copy()
        resultado["DELTA_HHI"] = 2 * resultado[player1] * resultado[player2]
        resultado = resultado.merge(hhi_atual, on="MICROREGIAO", how="left")
        resultado["HHI_POS"] = resultado["HHI_ATUAL"] + resultado["DELTA_HHI"]

        def classificar(row):
            if row["HHI_POS"] > 2500 and row["DELTA_HHI"] > 200:
                return "Alto"
            elif (
                (row["HHI_POS"] > 2500 and row["DELTA_HHI"] > 100)
                or (row["HHI_POS"] > 1500 and row["DELTA_HHI"] > 200)
            ):
                return "Médio"
            elif row["HHI_POS"] > 1500 and row["DELTA_HHI"] > 100:
                return "Baixo"
            else:
                return "Negligível"

        resultado["RISCO"] = resultado.apply(classificar, axis=1)

        return resultado



    agg = (
        base.groupby(["MICROREGIAO", "REDE_MAE"], as_index=False)["alunos"]
        .sum()
    )

    agg["TOTAL_REGIAO"] = agg.groupby("MICROREGIAO")["alunos"].transform("sum")
    agg = agg[agg["TOTAL_REGIAO"] >= min_alunos].copy()

    agg["SHARE"] = agg["alunos"] / agg["TOTAL_REGIAO"] * 100

    hhi_atual = (
        agg.groupby("MICROREGIAO")
        .apply(lambda x: pd.Series({
            "TOTAL_REGIAO": x["TOTAL_REGIAO"].iloc[0],
            "HHI_ATUAL": (x["SHARE"] ** 2).sum()
        }))
        .reset_index()
    )

    pivot = agg.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="SHARE",
        fill_value=0
    ).reset_index()

    for p in [player1, player2]:
        if p not in pivot.columns:
            pivot[p] = 0

    resultado = pivot[["MICROREGIAO", player1, player2]].copy()

    resultado = resultado.rename(columns={
        player1: f"SHARE_{player1}",
        player2: f"SHARE_{player2}"
    })

    resultado["DELTA_HHI"] = (
        2 * resultado[f"SHARE_{player1}"] * resultado[f"SHARE_{player2}"]
    )

    resultado = resultado.merge(hhi_atual, on="MICROREGIAO", how="left")

    resultado["HHI_POS"] = resultado["HHI_ATUAL"] + resultado["DELTA_HHI"]
    resultado["SHARE_NEWCO"] = (
        resultado[f"SHARE_{player1}"] + resultado[f"SHARE_{player2}"]
    )

    def classificar(row):
        if row["HHI_POS"] > 2500 and row["DELTA_HHI"] > 200:
            return "Alto"
        elif (
            (row["HHI_POS"] > 2500 and row["DELTA_HHI"] > 100)
            or (row["HHI_POS"] > 1500 and row["DELTA_HHI"] > 200)
        ):
            return "Médio"
        elif row["HHI_POS"] > 1500 and row["DELTA_HHI"] > 100:
            return "Baixo"
        else:
            return "Negligível"

    resultado["RISCO"] = resultado.apply(classificar, axis=1)

    resultado = resultado[[
        "MICROREGIAO",
        "TOTAL_REGIAO",
        f"SHARE_{player1}",
        f"SHARE_{player2}",
        "SHARE_NEWCO",
        "HHI_ATUAL",
        "DELTA_HHI",
        "HHI_POS",
        "RISCO"
    ]].sort_values("DELTA_HHI", ascending=False)

    col1, col2, col3, col4, col5, col6 = st.columns(6)

    col1.metric("Maior HHI pós-fusão", f"{resultado['HHI_POS'].max():.1f}")
    col2.metric("Maior ΔHHI", f"{resultado['DELTA_HHI'].max():.1f}")
    col3.metric("Microregiões analisadas", resultado["MICROREGIAO"].nunique())
    col4.metric("Regiões alto risco", (resultado["RISCO"] == "Alto").sum())
    col5.metric("Regiões médio risco", (resultado["RISCO"] == "Médio").sum())
    col6.metric("Regiões baixo risco", (resultado["RISCO"] == "Baixo").sum())

    st.subheader(f"Resultado: {player1} + {player2} | {modalidade}")

    st.subheader("Mapa de risco regulatótio: ΔHHI vs HHI pós-fusão")

    fig = px.scatter(
        resultado,
        x="HHI_POS",
        y="DELTA_HHI",
        color="RISCO",
        hover_data=[
            "MICROREGIAO",
            "TOTAL_REGIAO",
            f"SHARE_{player1}",
            f"SHARE_{player2}",
            "SHARE_NEWCO",
            "HHI_ATUAL",
            "DELTA_HHI",
            "HHI_POS"
        ],
        color_discrete_map={
            "Alto": "red",
            "Médio": "orange",
            "Baixo": "gold",
            "Negligível": "lightblue"
        },
        labels={
            "HHI_POS": "Post-Merger HHI",
            "DELTA_HHI": "Δ HHI"
        }
    )

    fig.update_traces(marker=dict(size=8, opacity=0.75))

    fig.update_layout(
        height=600,
        xaxis=dict(range=[0, 10000]),
        yaxis=dict(type="log", range=[0, 4]),  # 1 a 10.000
        template="plotly_white"
    )

    # linhas de referência CADE
    fig.add_vline(x=1500, line_dash="dash", line_color="gray")
    fig.add_vline(x=2500, line_dash="dash", line_color="gray")
    fig.add_hline(y=100, line_dash="dash", line_color="gray")
    fig.add_hline(y=200, line_dash="dash", line_color="gray")

    st.plotly_chart(fig, use_container_width=True)

    
    buffer = BytesIO()

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        resultado.to_excel(writer, sheet_name="Resultado", index=False)
        agg.to_excel(writer, sheet_name="Base_Agregada", index=False)

    st.download_button(
        label="Baixar Excel",
        data=buffer.getvalue(),
        file_name=f"M&A_{player1}_+_{player2}_{modalidade}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    st.subheader("Ranking das 21 combinações de M&A")

    ranking = []

    for p1, p2 in combinations(players, 2):
        res = simular_fusao(base, p1, p2, min_alunos)

        ranking.append({
            "Player 1": p1,
            "Player 2": p2,
            "Regiões analisadas": res["MICROREGIAO"].nunique(),
            "Alto risco": (res["RISCO"] == "Alto").sum(),
            "Médio risco": (res["RISCO"] == "Médio").sum(),
            "Baixo risco": (res["RISCO"] == "Baixo").sum(),
            "Negligível": (res["RISCO"] == "Negligível").sum(),
            "ΔHHI médio": res["DELTA_HHI"].mean(),
            "ΔHHI máximo": res["DELTA_HHI"].max(),
            "HHI pós médio": res["HHI_POS"].mean(),
            "HHI pós máximo": res["HHI_POS"].max(),
        })

    ranking_df = pd.DataFrame(ranking)

    ranking_df = ranking_df.sort_values(
        ["Alto risco", "Médio risco", "ΔHHI médio", "HHI pós médio"],
        ascending=[True, True, True, True]
    )


    # 👉 tabela dentro de expansor (fica muito mais clean)
    with st.expander("Ver ranking completo"):
        st.dataframe(ranking_df, use_container_width=True)

elif pagina == "Mapa Geográfico":
    render_geo()

elif pagina == "Overlay & Cross-Sell":
    render_cross_sell()