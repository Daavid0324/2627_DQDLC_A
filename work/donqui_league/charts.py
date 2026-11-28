from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Paleta accesible y consistente para asignar un color fijo a cada mánager
MANAGER_PALETTE = [
    "#0F766E",  # Teal oscuro
    "#2563EB",  # Azul real
    "#D97706",  # Ámbar
    "#DC2626",  # Rojo coral
    "#7C3AED",  # Violeta
    "#059669",  # Esmeralda
    "#DB2777",  # Magenta
    "#0284C7",  # Cian
    "#EA580C",  # Naranja
    "#4F46E5",  # Índigo
    "#65A30D",  # Lima oscuro
    "#475569",  # Pizarra
]


def build_manager_color_map(managers: list[str]) -> dict[str, str]:
    """Asigna un color determinista a cada mánager para mantener coherencia en toda la app."""
    return {
        m: MANAGER_PALETTE[idx % len(MANAGER_PALETTE)]
        for idx, m in enumerate(managers)
    }


def apply_clean_layout(
    fig: go.Figure,
    height: int = 400,
    title: str | None = None,
    top_margin: int = 65,
    right_margin: int = 30,
    bottom_margin: int = 35,
    legend_rows: int = 1,
) -> go.Figure:
    """
    Aplica márgenes, tamaños de fuente y espaciado de cabecera/leyenda homogéneos
    para evitar superposiciones entre título, leyenda horizontal y barra de herramientas de Plotly.
    """
    effective_top = max(top_margin, 52 + legend_rows * 26)
    if title is not None:
        fig.update_layout(
            title=dict(
                text=title,
                x=0.0,
                xref="container",
                xanchor="left",
                y=0.98,
                yanchor="top",
                font=dict(size=15),
                pad=dict(l=20, t=8),
            )
        )
    fig.update_layout(
        height=height,
        margin=dict(l=24, r=right_margin, t=effective_top, b=bottom_margin),
        font=dict(size=12),
    )
    return fig


def _style_top_legend(fig: go.Figure, legend_title: str | None = None, rows: int = 1) -> None:
    """Ubica la leyenda horizontal por debajo del título y por encima del área del gráfico."""
    y_pos = 1.07 if rows <= 1 else 1.13
    legend_cfg: dict = dict(
        orientation="h",
        yanchor="top",
        y=y_pos,
        xanchor="left",
        x=0.0,
        font=dict(size=11),
        bgcolor="rgba(255, 255, 255, 0.85)",
        tracegroupgap=6,
    )
    if legend_title:
        legend_cfg["title"] = dict(
            text=legend_title,
            side="left",
            font=dict(size=11, color="#475569"),
        )
    fig.update_layout(legend=legend_cfg)


def make_total_points_bar(
    view_df: pd.DataFrame,
    round_label: str,
    color_map: dict[str, str],
) -> go.Figure:
    bar_df = view_df.sort_values("Puntos Totales", ascending=True)
    max_pts = float(bar_df["Puntos Totales"].max()) if not bar_df.empty else 10.0
    fig = px.bar(
        bar_df,
        x="Puntos Totales",
        y="Mánager",
        orientation="h",
        text="Puntos Totales",
        color="Mánager",
        color_discrete_map=color_map,
        title=f"Puntos Totales ({round_label})",
    )
    fig.update_traces(
        textposition="outside",
        textfont=dict(size=12),
        cliponaxis=False,
    )
    apply_clean_layout(
        fig,
        height=410,
        title=f"Puntos Totales ({round_label})",
        top_margin=60,
        right_margin=55,
        legend_rows=0,
    )
    fig.update_layout(
        showlegend=False,
        xaxis=dict(
            title="Puntos Totales",
            tickfont=dict(size=12),
            range=[0, max_pts * 1.14],
        ),
        yaxis=dict(title="", tickfont=dict(size=12)),
    )
    return fig


def make_dumbbell_range_chart(view_df: pd.DataFrame, round_label: str) -> go.Figure:
    """
    Dumbbell plot: conecta Mínima y Máxima por mánager y marca la Media / J,
    permitiendo visualizar amplitud y centro de rendimiento de un vistazo.
    """
    range_df = view_df.sort_values("Media / J", ascending=True)
    fig = go.Figure()

    for _, r in range_df.iterrows():
        fig.add_trace(
            go.Scatter(
                x=[r["Mínima"], r["Máxima"]],
                y=[r["Mánager"], r["Mánager"]],
                mode="lines",
                line=dict(color="#94A3B8", width=3),
                showlegend=False,
                hoverinfo="skip",
            )
        )

    fig.add_trace(
        go.Scatter(
            name="Mínima",
            x=range_df["Mínima"],
            y=range_df["Mánager"],
            mode="markers+text",
            text=range_df["Mínima"],
            textposition="middle left",
            textfont=dict(size=11, color="#DC2626"),
            marker=dict(color="#DC2626", size=10, symbol="circle"),
            hovertemplate="<b>%{y}</b><br>Mínima: %{x} pts<extra></extra>",
        )
    )

    fig.add_trace(
        go.Scatter(
            name="Media / J",
            x=range_df["Media / J"],
            y=range_df["Mánager"],
            mode="markers",
            marker=dict(color="#0F766E", size=11, symbol="diamond"),
            hovertemplate="<b>%{y}</b><br>Media: %{x:.1f} pts<extra></extra>",
        )
    )

    fig.add_trace(
        go.Scatter(
            name="Máxima",
            x=range_df["Máxima"],
            y=range_df["Mánager"],
            mode="markers+text",
            text=range_df["Máxima"],
            textposition="middle right",
            textfont=dict(size=11, color="#2563EB"),
            marker=dict(color="#2563EB", size=10, symbol="circle"),
            hovertemplate="<b>%{y}</b><br>Máxima: %{x} pts<extra></extra>",
        )
    )

    span = max(10.0, float(range_df["Máxima"].max()) - float(range_df["Mínima"].min()))
    pad = max(12.0, span * 0.16)
    x_min = max(0.0, float(range_df["Mínima"].min()) - pad)
    x_max = float(range_df["Máxima"].max()) + pad

    apply_clean_layout(
        fig,
        height=410,
        title=f"Amplitud de Puntuación: Mínima · Media · Máxima ({round_label})",
        top_margin=65,
        right_margin=40,
        legend_rows=1,
    )
    _style_top_legend(fig, rows=1)
    fig.update_layout(
        xaxis=dict(title="Puntos", tickfont=dict(size=12), range=[x_min, x_max]),
        yaxis=dict(title="", tickfont=dict(size=12)),
    )
    return fig


def make_evolution_line_chart(
    sub_pts: pd.DataFrame,
    active_rounds: list[str],
    color_map: dict[str, str],
) -> go.Figure:
    df_melt = (
        sub_pts.reset_index()
        .rename(columns={"index": "Mánager"})
        .melt(id_vars="Mánager", var_name="Jornada", value_name="Puntos")
        .dropna(subset=["Puntos"])
    )
    df_melt["Puntos"] = df_melt["Puntos"].round(0).astype(int)

    n_mgr = df_melt["Mánager"].nunique()
    legend_rows = 2 if n_mgr > 5 else 1

    fig = px.line(
        df_melt,
        x="Jornada",
        y="Puntos",
        color="Mánager",
        color_discrete_map=color_map,
        category_orders={"Jornada": active_rounds},
        markers=True,
        title="Evolución de puntos por jornada",
    )
    fig.update_traces(
        marker=dict(size=7, line=dict(width=1, color="#111827")),
        line=dict(width=2.2),
    )
    apply_clean_layout(
        fig,
        height=440,
        title="Evolución de puntos por jornada",
        top_margin=65,
        right_margin=30,
        legend_rows=legend_rows,
    )
    _style_top_legend(fig, rows=legend_rows)
    fig.update_layout(
        hovermode="x unified",
        xaxis=dict(title="Jornada", tickfont=dict(size=12)),
        yaxis=dict(title="Puntos", tickfont=dict(size=12), rangemode="tozero"),
    )
    return fig


def make_points_heatmap(sub_pts: pd.DataFrame) -> go.Figure:
    pts_min = int(sub_pts.min().min()) if not sub_pts.isna().all().all() else 0
    pts_max = int(sub_pts.max().max()) if not sub_pts.isna().all().all() else 100

    fig = px.imshow(
        sub_pts,
        text_auto=".0f",
        aspect="auto",
        color_continuous_scale="Tealgrn",
        zmin=pts_min,
        zmax=pts_max,
        title="Matriz de puntos por jornada",
    )
    fig.update_traces(textfont=dict(size=12))
    apply_clean_layout(
        fig,
        height=380,
        title="Matriz de puntos por jornada",
        top_margin=60,
        right_margin=30,
        legend_rows=0,
    )
    fig.update_layout(
        coloraxis_colorbar=dict(title="Pts", thickness=14, len=0.85),
        xaxis=dict(title="Jornada", tickfont=dict(size=12)),
        yaxis=dict(title="", tickfont=dict(size=12)),
    )
    return fig


def make_regularity_quadrant_scatter(
    view_deep: pd.DataFrame,
    color_map: dict[str, str],
) -> go.Figure:
    """
    Scatter Media/J vs CV con líneas de referencia (medianas del grupo)
    formando 4 cuadrantes interpretables, sin leyenda de mánagers, con el nombre
    de cada mánager junto a su punto y etiquetas sin colisiones.
    """
    med_avg = float(view_deep["Media / J"].median()) if not view_deep.empty else 0.0
    med_cv = float(view_deep["CV"].median()) if not view_deep.empty else 0.0

    x_raw_min = float(view_deep["Media / J"].min()) if not view_deep.empty else 0.0
    x_raw_max = float(view_deep["Media / J"].max()) if not view_deep.empty else 100.0
    x_span = max(2.0, x_raw_max - x_raw_min)
    x_pad = max(1.6, x_span * 0.14)
    x_lo = x_raw_min - x_pad
    x_hi = x_raw_max + x_pad

    y_raw_max = float(view_deep["CV"].max()) if not view_deep.empty else 0.5
    y_hi = max(0.35, y_raw_max * 1.22)
    y_lo = 0.0

    fig = px.scatter(
        view_deep,
        x="Media / J",
        y="CV",
        size="Top 3 J",
        color="Mánager",
        color_discrete_map=color_map,
        text="Mánager",
        hover_name="Mánager",
        custom_data=["Mediana / J", "DE", "Top 3 J", "Victorias J"],
        title="Cuadrantes de Regularidad (CV) vs. Media por Jornada",
    )
    fig.update_traces(
        mode="markers+text",
        textposition="middle right",
        textfont=dict(size=11, color="#111827"),
        cliponaxis=False,
        marker=dict(line=dict(width=1.2, color="#111827"), opacity=0.9),
        hovertemplate=(
            "<b>%{hovertext}</b><br>"
            "Media / J: %{x:.1f} pts<br>"
            "CV: %{y:.2f}<br>"
            "Mediana / J: %{customdata[0]:.1f} pts<br>"
            "DE: %{customdata[1]:.1f}<br>"
            "Podios (Top 3): %{customdata[2]} · Victorias: %{customdata[3]}"
            "<extra></extra>"
        ),
    )

    fig.add_vline(
        x=med_avg,
        line_dash="dash",
        line_color="#64748B",
        annotation_text=f"Mediana Media ({med_avg:.1f})",
        annotation_position="top left",
        annotation_bgcolor="rgba(255, 255, 255, 0.9)",
        annotation_font=dict(size=10, color="#334155"),
    )

    fig.add_hline(
        y=med_cv,
        line_dash="dash",
        line_color="#64748B",
        annotation_text=f"Mediana CV ({med_cv:.2f})",
        annotation_position="right",
        annotation_yshift=12,
        annotation_bgcolor="rgba(255, 255, 255, 0.9)",
        annotation_font=dict(size=10, color="#334155"),
    )

    y_top_label = y_hi * 0.93
    y_bot_label = y_hi * 0.03

    if abs(y_top_label - med_cv) < y_hi * 0.08:
        y_top_label = min(y_hi * 0.96, med_cv + y_hi * 0.10)
    if abs(y_bot_label - med_cv) < y_hi * 0.08:
        y_bot_label = max(y_hi * 0.02, med_cv - y_hi * 0.10)

    quadrant_annotations = [
        dict(
            x=x_lo + (med_avg - x_lo) * 0.03 if med_avg > x_lo else x_lo,
            y=y_top_label,
            text="⚠️ Irregular bajo",
            showarrow=False,
            xanchor="left",
            yanchor="middle",
            bgcolor="rgba(255, 255, 255, 0.85)",
            font=dict(size=10, color="#DC2626"),
        ),
        dict(
            x=x_hi - (x_hi - med_avg) * 0.03 if x_hi > med_avg else x_hi,
            y=y_top_label,
            text="⚡ Explosivo / irregular",
            showarrow=False,
            xanchor="right",
            yanchor="middle",
            bgcolor="rgba(255, 255, 255, 0.85)",
            font=dict(size=10, color="#D97706"),
        ),
        dict(
            x=x_lo + (med_avg - x_lo) * 0.03 if med_avg > x_lo else x_lo,
            y=y_bot_label,
            text="🛡️ Regular bajo",
            showarrow=False,
            xanchor="left",
            yanchor="bottom",
            bgcolor="rgba(255, 255, 255, 0.85)",
            font=dict(size=10, color="#475569"),
        ),
        dict(
            x=x_hi - (x_hi - med_avg) * 0.03 if x_hi > med_avg else x_hi,
            y=y_bot_label,
            text="★ Élite regular",
            showarrow=False,
            xanchor="right",
            yanchor="bottom",
            bgcolor="rgba(255, 255, 255, 0.85)",
            font=dict(size=10, color="#0F766E"),
        ),
    ]
    for ann in quadrant_annotations:
        fig.add_annotation(**ann)

    apply_clean_layout(
        fig,
        height=440,
        title="Cuadrantes de Regularidad (CV) vs. Media por Jornada",
        top_margin=60,
        right_margin=45,
        bottom_margin=40,
        legend_rows=0,
    )
    fig.update_layout(
        showlegend=False,
        xaxis=dict(
            title="Media / J (mayor = mejor)",
            tickfont=dict(size=12),
            range=[x_lo, x_hi],
        ),
        yaxis=dict(
            title="CV (menor = más regular)",
            tickfont=dict(size=12),
            range=[y_lo, y_hi],
        ),
    )
    return fig


def make_captain_bonus_bar(
    view_deep: pd.DataFrame,
    color_map: dict[str, str],
) -> go.Figure:
    cap_df = view_deep.sort_values("Bonus Cap.", ascending=True)
    x_min_raw = float(cap_df["Bonus Cap."].min()) if not cap_df.empty else 0.0
    x_max_raw = float(cap_df["Bonus Cap."].max()) if not cap_df.empty else 10.0
    span = max(10.0, x_max_raw - x_min_raw)
    x_lo = min(0.0, x_min_raw - span * 0.14)
    x_hi = max(10.0, x_max_raw + span * 0.14)

    fig = px.bar(
        cap_df,
        x="Bonus Cap.",
        y="Mánager",
        orientation="h",
        text="Bonus Cap.",
        color="Mánager",
        color_discrete_map=color_map,
        title="Bonus Neto de Capitán por Mánager",
    )
    fig.update_traces(
        textposition="outside",
        textfont=dict(size=12),
        cliponaxis=False,
    )
    apply_clean_layout(
        fig,
        height=450,
        title="Bonus Neto de Capitán por Mánager",
        top_margin=60,
        right_margin=45,
        bottom_margin=40,
        legend_rows=0,
    )
    fig.update_layout(
        showlegend=False,
        xaxis=dict(
            title="Bonus Neto Capitán (pts)",
            tickfont=dict(size=12),
            range=[x_lo, x_hi],
        ),
        yaxis=dict(title="", tickfont=dict(size=12)),
    )
    return fig


def make_projection_chart(
    view_proj: pd.DataFrame,
    leader_pts: int,
    total_rounds: int,
) -> go.Figure:
    proj_long = view_proj.melt(
        id_vars=["Mánager"],
        value_vars=["Puntos Totales", "Proy. Media J17", "Proy. Forma J17"],
        var_name="Escenario",
        value_name="Puntos",
    )
    max_val = float(proj_long["Puntos"].max()) if not proj_long.empty else 100.0
    fig = px.bar(
        proj_long,
        x="Mánager",
        y="Puntos",
        color="Escenario",
        barmode="group",
        text_auto=".0f",
        color_discrete_map={
            "Puntos Totales": "#64748B",
            "Proy. Media J17": "#0F766E",
            "Proy. Forma J17": "#2563EB",
        },
        title=f"Puntos Actuales vs. Proyección a J{total_rounds} (Media vs. Últimas 3J)",
    )
    fig.update_traces(
        textposition="outside",
        textfont=dict(size=11),
        cliponaxis=False,
    )
    if leader_pts > 0:
        fig.add_hline(
            y=leader_pts,
            line_dash="dot",
            line_color="#DC2626",
            annotation_text=f"Líder actual ({leader_pts} pts)",
            annotation_position="top right",
            annotation_bgcolor="rgba(255, 255, 255, 0.85)",
            annotation_font=dict(size=11, color="#DC2626"),
        )

    apply_clean_layout(
        fig,
        height=460,
        title=f"Puntos Actuales vs. Proyección a J{total_rounds} (Media vs. Últimas 3J)",
        top_margin=65,
        right_margin=30,
        bottom_margin=45,
        legend_rows=1,
    )
    _style_top_legend(fig, rows=1)
    fig.update_layout(
        xaxis=dict(title="", tickfont=dict(size=12), tickangle=-20),
        yaxis=dict(
            title="Puntos",
            tickfont=dict(size=12),
            range=[0, max_val * 1.14],
        ),
    )
    return fig


def make_manager_mini_bars(
    chosen: str,
    active_rounds: list[str],
    df_pts: pd.DataFrame,
    df_cap_pts: pd.DataFrame,
    df_ga: pd.DataFrame,
    df_pac: pd.DataFrame,
    manager_color: str,
) -> tuple[go.Figure, go.Figure, go.Figure]:
    s_pts = df_pts.loc[chosen, active_rounds].rename("Puntos")
    max_pts = max(1.0, float(s_pts.max())) if not s_pts.empty else 10.0
    fig_m = px.bar(
        s_pts,
        x=s_pts.index,
        y="Puntos",
        text_auto=".0f",
        title=f"Puntos por jornada — {chosen}",
        color_discrete_sequence=[manager_color],
    )
    fig_m.update_traces(textposition="outside", textfont=dict(size=11), cliponaxis=False)
    apply_clean_layout(
        fig_m,
        height=330,
        title=f"Puntos por jornada — {chosen}",
        top_margin=58,
        right_margin=24,
        legend_rows=0,
    )
    fig_m.update_layout(
        showlegend=False,
        xaxis=dict(title="Jornada", tickfont=dict(size=11)),
        yaxis=dict(title="Puntos", tickfont=dict(size=11), range=[0, max_pts * 1.18]),
    )

    s_cap = df_cap_pts.loc[chosen, active_rounds].rename("Capitán")
    max_cap = max(1.0, float(s_cap.max())) if not s_cap.empty else 10.0
    fig_c = px.bar(
        s_cap,
        x=s_cap.index,
        y="Capitán",
        text_auto=".0f",
        title=f"Puntos capitán — {chosen}",
        color_discrete_sequence=["#0F766E"],
    )
    fig_c.update_traces(textposition="outside", textfont=dict(size=11), cliponaxis=False)
    apply_clean_layout(
        fig_c,
        height=330,
        title=f"Puntos capitán — {chosen}",
        top_margin=58,
        right_margin=24,
        legend_rows=0,
    )
    fig_c.update_layout(
        showlegend=False,
        xaxis=dict(title="Jornada", tickfont=dict(size=11)),
        yaxis=dict(title="Capitán", tickfont=dict(size=11), range=[0, max_cap * 1.18]),
    )

    df_of = pd.DataFrame(
        {
            "G+A": df_ga.loc[chosen, active_rounds],
            "PaC": df_pac.loc[chosen, active_rounds],
        }
    )
    max_of = max(1.0, float(df_of.max().max())) if not df_of.empty else 5.0
    fig_o = px.bar(
        df_of,
        x=df_of.index,
        y=["G+A", "PaC"],
        barmode="group",
        text_auto=".0f",
        color_discrete_map={"G+A": "#2563EB", "PaC": "#D97706"},
        title=f"Ofensiva (G+A) y PaC — {chosen}",
    )
    fig_o.update_traces(textposition="outside", textfont=dict(size=11), cliponaxis=False)
    apply_clean_layout(
        fig_o,
        height=345,
        title=f"Ofensiva (G+A) y PaC — {chosen}",
        top_margin=64,
        right_margin=24,
        legend_rows=1,
    )
    _style_top_legend(fig_o, rows=1)
    fig_o.update_layout(
        xaxis=dict(title="Jornada", tickfont=dict(size=11)),
        yaxis=dict(title="Total", tickfont=dict(size=11), range=[0, max_of * 1.18]),
    )
    return fig_m, fig_c, fig_o
