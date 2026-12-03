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
    height: int = 410,
    title: str | None = None,
    top_margin: int = 65,
    right_margin: int = 30,
    bottom_margin: int = 35,
) -> go.Figure:
    """Aplica layout responsivo, márgenes seguros y automargin para móvil y escritorio."""
    if title is not None:
        fig.update_layout(
            title=dict(
                text=title,
                font=dict(size=14),
                x=0.0,
                xanchor="left",
            )
        )
    fig.update_layout(
        autosize=True,
        height=height,
        margin=dict(l=16, r=right_margin, t=top_margin, b=bottom_margin),
        font=dict(size=12),
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def _add_collision_free_labels(
    fig: go.Figure,
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    label_col: str,
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    plot_width_px: float = 520.0,
    plot_height_px: float = 340.0,
) -> None:
    """
    Calcula coordenadas aproximadas en píxeles de cada punto y busca el desplazamiento
    (ax, ay) óptimo alrededor del marcador para evitar cualquier solape entre etiquetas
    y otros marcadores, incluso en pantallas estrechas.
    """
    x0, x1 = x_range
    y0, y1 = y_range
    x_span = max(x1 - x0, 1e-6)
    y_span = max(y1 - y0, 1e-6)

    def to_px(xv: float, yv: float) -> tuple[float, float]:
        px_x = ((xv - x0) / x_span) * plot_width_px
        px_y = ((y1 - yv) / y_span) * plot_height_px  # eje Y invertido en pantalla
        return px_x, px_y

    points_px = [to_px(float(r[x_col]), float(r[y_col])) for _, r in df.iterrows()]
    placed_boxes: list[tuple[float, float, float, float]] = []

    # Candidatos de desplazamiento en píxeles: (ax, ay)
    candidate_offsets = [
        (0, -18),
        (0, 20),
        (26, 0),
        (-26, 0),
        (22, -16),
        (-22, -16),
        (22, 18),
        (-22, 18),
        (0, -30),
        (0, 32),
        (36, -12),
        (-36, -12),
        (36, 14),
        (-36, 14),
    ]

    for idx, (_, row) in enumerate(df.iterrows()):
        label_txt = str(row[label_col])
        cx, cy = points_px[idx]
        # Ancho y alto estimados de la caja de texto en píxeles
        box_w = max(44.0, len(label_txt) * 6.8 + 8.0)
        box_h = 18.0

        best_offset = candidate_offsets[0]
        best_penalty = float("inf")

        for ax, ay in candidate_offsets:
            tx = cx + ax
            ty = cy + ay
            left = tx - box_w / 2.0
            right = tx + box_w / 2.0
            top = ty - box_h / 2.0
            bottom = ty + box_h / 2.0

            penalty = 0.0

            # Penalizar salida de los bordes del área de trazado
            if left < 4:
                penalty += (4 - left) * 50
            if right > plot_width_px - 4:
                penalty += (right - (plot_width_px - 4)) * 50
            if top < 4:
                penalty += (4 - top) * 50
            if bottom > plot_height_px - 4:
                penalty += (bottom - (plot_height_px - 4)) * 50

            # Penalizar solape con otros marcadores
            for j, (ox, oy) in enumerate(points_px):
                if j == idx:
                    continue
                if (left - 8 <= ox <= right + 8) and (top - 8 <= oy <= bottom + 8):
                    penalty += 800.0

            # Penalizar solape con cajas de texto ya colocadas
            for b_l, b_t, b_r, b_b in placed_boxes:
                overlap_x = min(right, b_r) - max(left, b_l)
                overlap_y = min(bottom, b_b) - max(top, b_t)
                if overlap_x > -4 and overlap_y > -4:
                    penalty += max(1.0, overlap_x + 4) * max(1.0, overlap_y + 4) * 20.0

            if penalty < best_penalty:
                best_penalty = penalty
                best_offset = (ax, ay)
                if penalty == 0.0:
                    break

        ax_f, ay_f = best_offset
        tx_f, ty_f = cx + ax_f, cy + ay_f
        placed_boxes.append(
            (tx_f - box_w / 2.0, ty_f - box_h / 2.0, tx_f + box_w / 2.0, ty_f + box_h / 2.0)
        )

        # Mostrar línea guía sutil solo si la etiqueta tuvo que desplazarse lejos
        needs_leader = (ax_f ** 2 + ay_f ** 2) > (24 ** 2)
        fig.add_annotation(
            x=float(row[x_col]),
            y=float(row[y_col]),
            text=label_txt,
            ax=ax_f,
            ay=ay_f,
            xref="x",
            yref="y",
            axref="pixel",
            ayref="pixel",
            showarrow=needs_leader,
            arrowhead=0,
            arrowwidth=1,
            arrowcolor="#94A3B8",
            bgcolor="rgba(255, 255, 255, 0.78)",
            borderpad=2,
            font=dict(size=11, color="#111827"),
        )


def make_total_points_bar(
    view_df: pd.DataFrame,
    round_label: str,
    color_map: dict[str, str],
) -> go.Figure:
    bar_df = view_df.sort_values("Puntos Totales", ascending=True)
    max_pts = float(bar_df["Puntos Totales"].max()) if not bar_df.empty else 100.0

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
        textfont=dict(size=11),
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Puntos Totales: %{x} pts<extra></extra>",
    )
    apply_clean_layout(
        fig,
        height=420,
        title=f"Puntos Totales ({round_label})",
        top_margin=55,
        right_margin=45,
    )
    fig.update_layout(
        showlegend=False,
        xaxis=dict(
            title="Puntos Totales",
            tickfont=dict(size=11),
            range=[0, max_pts * 1.15],
        ),
        yaxis=dict(title="", tickfont=dict(size=11)),
    )
    return fig


def make_dumbbell_range_chart(view_df: pd.DataFrame, round_label: str) -> go.Figure:
    """
    Dumbbell plot: conecta Mínima y Máxima por mánager y marca la Media / J,
    con margen extra en ambos extremos para evitar cortes de texto en móvil.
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
            textfont=dict(size=10, color="#DC2626"),
            marker=dict(color="#DC2626", size=9, symbol="circle"),
            hovertemplate="<b>%{y}</b><br>Mínima: %{x} pts<extra></extra>",
        )
    )

    fig.add_trace(
        go.Scatter(
            name="Media / J",
            x=range_df["Media / J"],
            y=range_df["Mánager"],
            mode="markers",
            marker=dict(color="#0F766E", size=10, symbol="diamond"),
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
            textfont=dict(size=10, color="#2563EB"),
            marker=dict(color="#2563EB", size=9, symbol="circle"),
            hovertemplate="<b>%{y}</b><br>Máxima: %{x} pts<extra></extra>",
        )
    )

    x_min = max(0, float(range_df["Mínima"].min()) - 15)
    x_max = float(range_df["Máxima"].max()) + 16

    apply_clean_layout(
        fig,
        height=420,
        title=f"Amplitud: Mínima · Media · Máxima ({round_label})",
        top_margin=80,
        right_margin=30,
    )
    fig.update_layout(
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        xaxis=dict(title="Puntos", tickfont=dict(size=11), range=[x_min, x_max]),
        yaxis=dict(title="", tickfont=dict(size=11)),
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
        marker=dict(size=6, line=dict(width=1, color="#111827")),
        line=dict(width=2),
    )
    apply_clean_layout(
        fig,
        height=450,
        title="Evolución de puntos por jornada",
        top_margin=95,
        right_margin=20,
    )
    fig.update_layout(
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        xaxis=dict(title="Jornada", tickfont=dict(size=11), tickangle=-30),
        yaxis=dict(title="Puntos", tickfont=dict(size=11), rangemode="tozero"),
    )
    return fig


def make_cumulative_rank_chart(
    all_pts: pd.DataFrame,
    active_managers: list[str],
    active_rounds: list[str],
    color_map: dict[str, str],
) -> go.Figure:
    """Bump chart responsivo de puesto acumulado en la general."""
    cum_pts = all_pts.fillna(0).cumsum(axis=1)
    cum_ranks = cum_pts.rank(axis=0, ascending=False, method="min").astype(int)
    sub_ranks = cum_ranks.loc[active_managers, active_rounds]

    df_melt = (
        sub_ranks.reset_index()
        .rename(columns={"index": "Mánager"})
        .melt(id_vars="Mánager", var_name="Jornada", value_name="Puesto")
    )

    fig = px.line(
        df_melt,
        x="Jornada",
        y="Puesto",
        color="Mánager",
        color_discrete_map=color_map,
        category_orders={"Jornada": active_rounds},
        markers=True,
        title="Evolución del puesto en la clasificación general",
    )
    fig.update_traces(
        marker=dict(size=7, line=dict(width=1, color="#111827")),
        line=dict(width=2.3),
    )
    apply_clean_layout(
        fig,
        height=450,
        title="Evolución del puesto en la clasificación general",
        top_margin=95,
        right_margin=20,
    )
    n_mgr = len(all_pts)
    fig.update_layout(
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        xaxis=dict(title="Jornada", tickfont=dict(size=11), tickangle=-30),
        yaxis=dict(
            title="Posición",
            tickfont=dict(size=11),
            autorange=False,
            range=[n_mgr + 0.6, 0.4],
            dtick=1,
        ),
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
    fig.update_traces(textfont=dict(size=11))
    apply_clean_layout(
        fig,
        height=400,
        title="Matriz de puntos por jornada",
        top_margin=55,
        right_margin=20,
    )
    fig.update_layout(
        coloraxis_colorbar=dict(title="Pts", thickness=12, len=0.85),
        xaxis=dict(title="Jornada", tickfont=dict(size=11), tickangle=-30),
        yaxis=dict(title="", tickfont=dict(size=11)),
    )
    return fig


def make_regularity_quadrant_scatter(
    view_deep: pd.DataFrame,
    color_map: dict[str, str],
) -> go.Figure:
    """
    Scatter Media/J vs CV con etiquetas sin solape junto a cada marcador,
    sin leyenda y adaptado a cualquier ancho de pantalla.
    """
    med_avg = float(view_deep["Media / J"].median()) if not view_deep.empty else 0.0
    med_cv = float(view_deep["CV"].median()) if not view_deep.empty else 0.0

    ordered_df = view_deep.sort_values(["Media / J", "CV"], ascending=[True, True]).reset_index(drop=True)

    fig = px.scatter(
        ordered_df,
        x="Media / J",
        y="CV",
        size="Top 3 J",
        color="Mánager",
        color_discrete_map=color_map,
        hover_name="Mánager",
        custom_data=["Mediana / J", "DE", "Top 3 J", "Victorias J"],
        title="Cuadrantes de Regularidad (CV) vs. Media por Jornada",
    )
    fig.update_traces(
        marker=dict(line=dict(width=1.2, color="#111827"), opacity=0.92),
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

    raw_x_min = float(ordered_df["Media / J"].min()) if not ordered_df.empty else 0.0
    raw_x_max = float(ordered_df["Media / J"].max()) if not ordered_df.empty else 100.0
    x_pad = max(2.8, (raw_x_max - raw_x_min) * 0.16)
    x_min = raw_x_min - x_pad
    x_max = raw_x_max + x_pad

    raw_y_max = float(ordered_df["CV"].max()) if not ordered_df.empty else 0.5
    y_min = 0.0
    y_max = max(0.1, raw_y_max * 1.18)

    # Colocar nombres de mánagers junto a los marcadores evitando colisiones
    _add_collision_free_labels(
        fig=fig,
        df=ordered_df,
        x_col="Media / J",
        y_col="CV",
        label_col="Mánager",
        x_range=(x_min, x_max),
        y_range=(y_min, y_max),
    )

    fig.add_vline(
        x=med_avg,
        line_dash="dash",
        line_color="#64748B",
        annotation_text=f"Mediana ({med_avg:.1f})",
        annotation_position="top left",
        annotation_font=dict(size=10, color="#475569"),
    )
    fig.add_hline(
        y=med_cv,
        line_dash="dash",
        line_color="#64748B",
        annotation_text=f"Mediana CV ({med_cv:.2f})",
        annotation_position="bottom right",
        annotation_font=dict(size=10, color="#475569"),
    )

    fig.add_annotation(
        x=x_max, y=0.008, text="★ Élite regular", showarrow=False,
        xanchor="right", yanchor="bottom", font=dict(size=10, color="#0F766E"),
    )
    fig.add_annotation(
        x=x_max, y=y_max * 0.98, text="⚡ Explosivo", showarrow=False,
        xanchor="right", yanchor="top", font=dict(size=10, color="#D97706"),
    )
    fig.add_annotation(
        x=x_min, y=0.008, text="🛡️ Regular bajo", showarrow=False,
        xanchor="left", yanchor="bottom", font=dict(size=10, color="#475569"),
    )
    fig.add_annotation(
        x=x_min, y=y_max * 0.98, text="⚠️ Irregular bajo", showarrow=False,
        xanchor="left", yanchor="top", font=dict(size=10, color="#DC2626"),
    )

    apply_clean_layout(
        fig,
        height=440,
        title="Cuadrantes de Regularidad (CV) vs. Media / J",
        top_margin=60,
        right_margin=25,
    )
    fig.update_layout(
        showlegend=False,
        xaxis=dict(title="Media / J (mayor = mejor)", tickfont=dict(size=11), range=[x_min, x_max]),
        yaxis=dict(title="CV (menor = más regular)", tickfont=dict(size=11), range=[y_min, y_max]),
    )
    return fig


def make_captain_bonus_bar(
    view_deep: pd.DataFrame,
    color_map: dict[str, str],
) -> go.Figure:
    cap_df = view_deep.sort_values("Bonus Cap.", ascending=True)
    max_bonus = float(cap_df["Bonus Cap."].max()) if not cap_df.empty else 100.0
    min_bonus = min(0.0, float(cap_df["Bonus Cap."].min()) if not cap_df.empty else 0.0)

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
        textfont=dict(size=11),
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Bonus Neto Capitán: %{x} pts<extra></extra>",
    )
    apply_clean_layout(
        fig,
        height=440,
        title="Bonus Neto de Capitán por Mánager",
        top_margin=60,
        right_margin=45,
    )
    fig.update_layout(
        showlegend=False,
        xaxis=dict(
            title="Bonus Neto Capitán (pts)",
            tickfont=dict(size=11),
            range=[min_bonus, max_bonus * 1.16],
        ),
        yaxis=dict(title="", tickfont=dict(size=11)),
    )
    return fig


def make_projection_chart(
    view_proj: pd.DataFrame,
    leader_pts: int,
    total_rounds: int,
) -> go.Figure:
    """
    Gráfico agrupado responsivo: muestra valores sobre barras solo cuando hay <= 5 mánagers
    para evitar solape en pantallas estrechas, y siempre en el hover unificado.
    """
    proj_long = view_proj.melt(
        id_vars=["Mánager"],
        value_vars=["Puntos Totales", "Proy. Media J17", "Proy. Forma J17"],
        var_name="Escenario",
        value_name="Puntos",
    )
    show_bar_numbers = len(view_proj) <= 5

    fig = px.bar(
        proj_long,
        x="Mánager",
        y="Puntos",
        color="Escenario",
        barmode="group",
        text_auto=".0f" if show_bar_numbers else False,
        color_discrete_map={
            "Puntos Totales": "#64748B",
            "Proy. Media J17": "#0F766E",
            "Proy. Forma J17": "#2563EB",
        },
        title=f"Puntos Actuales vs. Proyección a J{total_rounds}",
    )
    if show_bar_numbers:
        fig.update_traces(textposition="outside", textfont=dict(size=10), cliponaxis=False)

    if leader_pts > 0:
        fig.add_hline(
            y=leader_pts,
            line_dash="dot",
            line_color="#DC2626",
            annotation_text=f"Líder actual ({leader_pts})",
            annotation_position="top right",
            annotation_font=dict(size=10, color="#DC2626"),
        )

    apply_clean_layout(
        fig,
        height=450,
        title=f"Puntos Actuales vs. Proyección a J{total_rounds}",
        top_margin=85,
        right_margin=20,
    )
    fig.update_layout(
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        xaxis=dict(title="", tickfont=dict(size=11), tickangle=-35),
        yaxis=dict(title="Puntos", tickfont=dict(size=11), rangemode="tozero"),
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
    max_p = float(s_pts.max()) if not s_pts.empty else 100.0
    fig_m = px.bar(
        s_pts,
        x=s_pts.index,
        y="Puntos",
        text_auto=".0f",
        title=f"Puntos por jornada — {chosen}",
        color_discrete_sequence=[manager_color],
    )
    fig_m.update_traces(textposition="outside", textfont=dict(size=10), cliponaxis=False)
    apply_clean_layout(fig_m, height=330, title=f"Puntos por jornada — {chosen}", top_margin=55)
    fig_m.update_layout(
        showlegend=False,
        xaxis=dict(title="Jornada", tickfont=dict(size=10), tickangle=-35),
        yaxis=dict(title="Puntos", tickfont=dict(size=10), range=[0, max(10.0, max_p * 1.18)]),
    )

    s_cap = df_cap_pts.loc[chosen, active_rounds].rename("Capitán")
    max_c = float(s_cap.max()) if not s_cap.empty else 30.0
    fig_c = px.bar(
        s_cap,
        x=s_cap.index,
        y="Capitán",
        text_auto=".0f",
        title=f"Puntos capitán — {chosen}",
        color_discrete_sequence=["#0F766E"],
    )
    fig_c.update_traces(textposition="outside", textfont=dict(size=10), cliponaxis=False)
    apply_clean_layout(fig_c, height=330, title=f"Puntos capitán — {chosen}", top_margin=55)
    fig_c.update_layout(
        showlegend=False,
        xaxis=dict(title="Jornada", tickfont=dict(size=10), tickangle=-35),
        yaxis=dict(title="Capitán", tickfont=dict(size=10), range=[0, max(5.0, max_c * 1.18)]),
    )

    df_of = pd.DataFrame(
        {
            "G+A": df_ga.loc[chosen, active_rounds],
            "PaC": df_pac.loc[chosen, active_rounds],
        }
    )
    fig_o = px.bar(
        df_of,
        x=df_of.index,
        y=["G+A", "PaC"],
        barmode="group",
        text_auto=False,
        color_discrete_map={"G+A": "#2563EB", "PaC": "#D97706"},
        title=f"Ofensiva (G+A) y PaC — {chosen}",
    )
    apply_clean_layout(fig_o, height=330, title=f"Ofensiva (G+A) y PaC — {chosen}", top_margin=75)
    fig_o.update_layout(
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11),
        ),
        xaxis=dict(title="Jornada", tickfont=dict(size=10), tickangle=-35),
        yaxis=dict(title="Total", tickfont=dict(size=10), rangemode="tozero"),
    )
    return fig_m, fig_c, fig_o
