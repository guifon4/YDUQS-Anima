import pandas as pd
import streamlit as st
import plotly.express as px

bases = {
    "EAD": "ead_final.xlsx",
    "Presencial": "presencial_final.xlsx",
    "Medicina": "presencial_medicina_final.xlsx"
}

players = [
    "Ânima",
    "YDUQS",
    "Vitru",
    "Afya",
    "Cogna",
    "Cruzeiro do Sul",
    "Ser Educacional"
]


@st.cache_data
def carregar_share_por_modalidade(modalidade):
    base = pd.read_excel(bases[modalidade])
    base.columns = base.columns.str.strip()

    agg = (
        base.groupby(["MICROREGIAO", "REDE_MAE"], as_index=False)["alunos"]
        .sum()
    )

    agg["TOTAL_REGIAO"] = agg.groupby("MICROREGIAO")["alunos"].transform("sum")
    agg["SHARE"] = agg["alunos"] / agg["TOTAL_REGIAO"] * 100

    return agg


def render_cross_sell():
    st.header("Overlay & Cross-Sell Geográfico")
    st.caption("Sobreposição horizontal e complementariedade entre verticais")

    # =====================================================
    # 1. OVERLAY HORIZONTAL
    # =====================================================

    st.markdown("---")
    st.subheader("1. Overlay Horizontal")

    col1, col2, col3 = st.columns(3)

    with col1:
        player1 = st.selectbox("Empresa 1", players, index=0, key="overlay_p1")

    with col2:
        player2 = st.selectbox("Empresa 2", players, index=1, key="overlay_p2")

    with col3:
        modalidade_overlay = st.selectbox(
            "Modalidade",
            list(bases.keys()),
            key="overlay_modalidade"
        )

    if player1 == player2:
        st.warning("Escolha empresas diferentes.")
        st.stop()

    agg = carregar_share_por_modalidade(modalidade_overlay)

    # Shares por microregião
    pivot = agg.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="SHARE",
        fill_value=0
    ).reset_index()

    total = agg.groupby("MICROREGIAO", as_index=False)["TOTAL_REGIAO"].max()
    pivot = pivot.merge(total, on="MICROREGIAO", how="left")

    for p in [player1, player2]:
        if p not in pivot.columns:
            pivot[p] = 0

    # Alunos por microregião
    alunos_pivot = agg.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="alunos",
        fill_value=0
    ).reset_index()

    for p in [player1, player2]:
        if p not in alunos_pivot.columns:
            alunos_pivot[p] = 0

    pivot = pivot.merge(
        alunos_pivot[["MICROREGIAO", player1, player2]].rename(columns={
            player1: f"ALUNOS_{player1}",
            player2: f"ALUNOS_{player2}"
        }),
        on="MICROREGIAO",
        how="left"
    )

    pivot["ALUNOS_NEWCO"] = (
        pivot[f"ALUNOS_{player1}"] + pivot[f"ALUNOS_{player2}"]
    )

    # Remover regiões sem alunos da NewCo
    pivot = pivot[pivot["ALUNOS_NEWCO"] > 0].copy()

    # Overlay = menor share entre as duas empresas
    pivot["OVERLAY"] = pivot[[player1, player2]].min(axis=1)

    # Buckets iguais ao Excel
    # =========================
    # Faixas dinâmicas de overlay
    # =========================

    # =====================================================
# Thresholds dinâmicos
# =====================================================

    st.markdown("### Thresholds de Overlay")

    col_t1, col_t2, col_t3 = st.columns(3)

    with col_t1:
        t1 = st.number_input(
            "Threshold 1 (%)",
            min_value=0.0,
            max_value=100.0,
            value=3.0,
            step=0.5
        )

    with col_t2:
        t2 = st.number_input(
            "Threshold 2 (%)",
            min_value=0.0,
            max_value=100.0,
            value=6.0,
            step=0.5
        )

    with col_t3:
        t3 = st.number_input(
            "Threshold 3 (%)",
            min_value=0.0,
            max_value=100.0,
            value=9.0,
            step=0.5
        )

    st.caption(
        f"""
        Faixas:
        overlap < {t1:.1f}% |
        {t1:.1f}%–{t2:.1f}% |
        {t2:.1f}%–{t3:.1f}% |
        overlap ≥ {t3:.1f}%
        """
    )

    # =====================================================
    # Faixas de overlay
    # =====================================================

    def faixa_overlay(x):

        if x < t1:
            return f"<{t1:.0f}%"

        elif x < t2:
            return f"{t1:.0f}%–{t2:.0f}%"

        elif x < t3:
            return f"{t2:.0f}%–{t3:.0f}%"

        else:
            return f">={t3:.0f}%"


    pivot["CATEGORIA"] = pivot["OVERLAY"].apply(faixa_overlay)

    ordem = [
        f"<{t1:.0f}%",
        f"{t1:.0f}%–{t2:.0f}%",
        f"{t2:.0f}%–{t3:.0f}%",
        f">={t3:.0f}%"
    ]

    pivot["CATEGORIA"] = pd.Categorical(
        pivot["CATEGORIA"],
        categories=ordem,
        ordered=True
    )

    # =====================================================
    # Resumo do overlay
    # =====================================================

    resumo = (
        pivot.groupby("CATEGORIA", as_index=False, observed=False)
        .agg(
            MICROREGIOES=("MICROREGIAO", "count"),
            ALUNOS_NEWCO=("ALUNOS_NEWCO", "sum")
        )
    )

    total_newco = resumo["ALUNOS_NEWCO"].sum()

    resumo["PCT_ALUNOS_NEWCO"] = (
        resumo["ALUNOS_NEWCO"] / total_newco
    )

    resumo["LABEL"] = (
        (resumo["PCT_ALUNOS_NEWCO"] * 100)
        .round(1)
        .astype(str)
        + "%"
    )

    # =====================================================
    # Gráfico
    # =====================================================

    fig_overlay = px.bar(
        resumo,
        x="CATEGORIA",
        y="PCT_ALUNOS_NEWCO",
        text="LABEL",
        labels={
            "CATEGORIA": "Faixa de Overlay",
            "PCT_ALUNOS_NEWCO": "% dos Alunos da NewCo"
        },
        title=f"Distribuição de Alunos por Faixa de Overlay | {player1} + {player2} | {modalidade_overlay}"
    )

    fig_overlay.update_traces(
        marker_color="rgba(74,32,113,0.75)",
        textposition="outside"
    )

    fig_overlay.update_layout(
        height=500,
        showlegend=False,
        yaxis_tickformat=".0%"
    )

    st.plotly_chart(fig_overlay, use_container_width=True)

    # Scatter: overlap vs tamanho do mercado
    st.subheader("Overlay vs Tamanho do Mercado")

    fig_scatter_overlay = px.scatter(
        pivot,
        x="TOTAL_REGIAO",
        y="OVERLAY",
        size="ALUNOS_NEWCO",
        hover_name="MICROREGIAO",
        hover_data={
            player1: ":.1f",
            player2: ":.1f",
            f"ALUNOS_{player1}": ":,.0f",
            f"ALUNOS_{player2}": ":,.0f",
            "ALUNOS_NEWCO": ":,.0f",
            "TOTAL_REGIAO": ":,.0f",
            "OVERLAY": ":.1f",
            "CATEGORIA": True
        },
        labels={
            "TOTAL_REGIAO": "Alunos na Microregião",
            "OVERLAY": "Overlay (%)",
            "ALUNOS_NEWCO": "Alunos NewCo"
        },
        title=f"Overlay Geográfico | {player1} + {player2} | {modalidade_overlay}"
    )

    fig_scatter_overlay.update_traces(
        marker=dict(
            color="rgba(74,32,113,0.65)",
            line=dict(width=1, color="white")
        )
    )

    fig_scatter_overlay.add_hline(y=3, line_dash="dash", line_color="gray")
    fig_scatter_overlay.add_hline(y=6, line_dash="dash", line_color="gray")
    fig_scatter_overlay.add_hline(y=9, line_dash="dash", line_color="gray")

    fig_scatter_overlay.update_layout(height=650)

    st.plotly_chart(fig_scatter_overlay, use_container_width=True)

    st.dataframe(
        pivot[[
            "MICROREGIAO",
            "TOTAL_REGIAO",
            player1,
            player2,
            f"ALUNOS_{player1}",
            f"ALUNOS_{player2}",
            "ALUNOS_NEWCO",
            "OVERLAY",
            "CATEGORIA"
        ]].sort_values("OVERLAY", ascending=False),
        use_container_width=True
    )

    # =====================================================
    # 2. CROSS-SELL VERTICAL
    # =====================================================

    st.markdown("---")
    st.subheader("2. Cross-Sell Vertical")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        empresa_a = st.selectbox("Empresa A", players, index=1, key="cross_empresa_a")

    with col2:
        modalidade_a = st.selectbox(
            "Vertical A",
            list(bases.keys()),
            index=0,
            key="cross_mod_a"
        )

    with col3:
        empresa_b = st.selectbox("Empresa B", players, index=0, key="cross_empresa_b")

    with col4:
        modalidade_b = st.selectbox(
            "Vertical B",
            list(bases.keys()),
            index=2,
            key="cross_mod_b"
        )

    agg_a = carregar_share_por_modalidade(modalidade_a)
    agg_b = carregar_share_por_modalidade(modalidade_b)

    pivot_a = agg_a.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="SHARE",
        fill_value=0
    ).reset_index()

    pivot_b = agg_b.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="SHARE",
        fill_value=0
    ).reset_index()

    alunos_a = agg_a.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="alunos",
        fill_value=0
    ).reset_index()

    alunos_b = agg_b.pivot_table(
        index="MICROREGIAO",
        columns="REDE_MAE",
        values="alunos",
        fill_value=0
    ).reset_index()

    total_a = agg_a.groupby("MICROREGIAO", as_index=False)["TOTAL_REGIAO"].max()
    total_b = agg_b.groupby("MICROREGIAO", as_index=False)["TOTAL_REGIAO"].max()

    for p in [empresa_a]:
        if p not in pivot_a.columns:
            pivot_a[p] = 0
        if p not in alunos_a.columns:
            alunos_a[p] = 0

    for p in [empresa_b]:
        if p not in pivot_b.columns:
            pivot_b[p] = 0
        if p not in alunos_b.columns:
            alunos_b[p] = 0

    col_share_a = f"{empresa_a}_{modalidade_a}"
    col_share_b = f"{empresa_b}_{modalidade_b}"

    col_alunos_a = f"ALUNOS_{empresa_a}_{modalidade_a}"
    col_alunos_b = f"ALUNOS_{empresa_b}_{modalidade_b}"

    cross = pivot_a[["MICROREGIAO", empresa_a]].rename(
        columns={empresa_a: col_share_a}
    )

    cross = cross.merge(
        pivot_b[["MICROREGIAO", empresa_b]].rename(
            columns={empresa_b: col_share_b}
        ),
        on="MICROREGIAO",
        how="outer"
    )

    cross = cross.merge(
        alunos_a[["MICROREGIAO", empresa_a]].rename(
            columns={empresa_a: col_alunos_a}
        ),
        on="MICROREGIAO",
        how="left"
    )

    cross = cross.merge(
        alunos_b[["MICROREGIAO", empresa_b]].rename(
            columns={empresa_b: col_alunos_b}
        ),
        on="MICROREGIAO",
        how="left"
    )

    cross = cross.merge(
        total_a.rename(columns={"TOTAL_REGIAO": f"TOTAL_{modalidade_a}"}),
        on="MICROREGIAO",
        how="left"
    )

    cross = cross.merge(
        total_b.rename(columns={"TOTAL_REGIAO": f"TOTAL_{modalidade_b}"}),
        on="MICROREGIAO",
        how="left"
    )

    cross = cross.fillna(0)

    cross["CROSS_SELL"] = cross[[col_share_a, col_share_b]].min(axis=1)

    cross["ALUNOS_CROSS"] = cross[col_alunos_a] + cross[col_alunos_b]

    st.subheader("Distribuição de Alunos por Faixa de Cross-Sell")

    def faixa_cross_sell(x):
        if x < t1:
            return f"<{t1:.0f}%"
        elif x < t2:
            return f"{t1:.0f}%–{t2:.0f}%"
        elif x < t3:
            return f"{t2:.0f}%–{t3:.0f}%"
        else:
            return f">={t3:.0f}%"

    cross["CATEGORIA_CROSS"] = cross["CROSS_SELL"].apply(faixa_cross_sell)

    ordem_cross = [
        f"<{t1:.0f}%",
        f"{t1:.0f}%–{t2:.0f}%",
        f"{t2:.0f}%–{t3:.0f}%",
        f">={t3:.0f}%"
    ]

    cross["CATEGORIA_CROSS"] = pd.Categorical(
        cross["CATEGORIA_CROSS"],
        categories=ordem_cross,
        ordered=True
    )

    resumo_cross = (
        cross.groupby("CATEGORIA_CROSS", as_index=False, observed=False)
        .agg(
            ALUNOS_CROSS=("ALUNOS_CROSS", "sum"),
            MICROREGIOES=("MICROREGIAO", "count")
        )
    )

    total_cross = resumo_cross["ALUNOS_CROSS"].sum()

    resumo_cross["PCT_ALUNOS_CROSS"] = resumo_cross["ALUNOS_CROSS"] / total_cross

    resumo_cross["LABEL"] = (
        (resumo_cross["PCT_ALUNOS_CROSS"] * 100)
        .round(1)
        .astype(str)
        + "%"
    )

    fig_cross_bar = px.bar(
        resumo_cross,
        x="CATEGORIA_CROSS",
        y="PCT_ALUNOS_CROSS",
        text="LABEL",
        labels={
            "CATEGORIA_CROSS": "Faixa de Cross-Sell",
            "PCT_ALUNOS_CROSS": "% dos Alunos nas Verticais"
        },
        title=f"Distribuição de Alunos por Faixa de Cross-Sell | {empresa_a} {modalidade_a} × {empresa_b} {modalidade_b}"
    )

    fig_cross_bar.update_traces(
        marker_color="rgba(15,175,190,0.75)",
        textposition="outside"
    )

    fig_cross_bar.update_layout(
        height=500,
        showlegend=False,
        yaxis_tickformat=".0%"
    )

    st.plotly_chart(fig_cross_bar, use_container_width=True)

    cross["MERCADO_RELEVANTE"] = (
        cross[[f"TOTAL_{modalidade_a}", f"TOTAL_{modalidade_b}"]]
        .sum(axis=1)
    )

    cross["CROSS_SELL_SCORE"] = (
        cross["CROSS_SELL"] * cross["ALUNOS_CROSS"]
    )

    cross = cross[cross["ALUNOS_CROSS"] > 0].copy()

    fig_cross = px.scatter(
        cross,
        x=col_share_a,
        y=col_share_b,
        size="ALUNOS_CROSS",
        hover_name="MICROREGIAO",
        hover_data={
            col_share_a: ":.1f",
            col_share_b: ":.1f",
            col_alunos_a: ":,.0f",
            col_alunos_b: ":,.0f",
            "CROSS_SELL": ":.1f",
            "ALUNOS_CROSS": ":,.0f",
            "MERCADO_RELEVANTE": ":,.0f",
            "CROSS_SELL_SCORE": ":,.0f"
        },
        labels={
            col_share_a: f"Share {empresa_a} - {modalidade_a}",
            col_share_b: f"Share {empresa_b} - {modalidade_b}",
            "CROSS_SELL": "Cross-Sell (%)",
            "ALUNOS_CROSS": "Alunos nas Verticais"
        },
        title=f"Cross-Sell Vertical | {empresa_a} {modalidade_a} × {empresa_b} {modalidade_b}"
    )

    fig_cross.update_traces(
        marker=dict(
            color="rgba(15,175,190,0.75)",
            line=dict(width=1, color="white")
        )
    )

    st.plotly_chart(fig_cross, use_container_width=True)

    st.dataframe(
        cross[[
            "MICROREGIAO",
            col_share_a,
            col_share_b,
            col_alunos_a,
            col_alunos_b,
            "CROSS_SELL",
            "ALUNOS_CROSS",
            "MERCADO_RELEVANTE",
            "CROSS_SELL_SCORE"
        ]].sort_values("CROSS_SELL_SCORE", ascending=False),
        use_container_width=True
    )