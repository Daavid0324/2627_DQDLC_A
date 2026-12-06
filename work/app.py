from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Donqui League — Analytics",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

EXCEL_FILENAME = "262701_DQDLC_A_v003.xlsx"
MERCADO_EXCEL_FILENAME = "mercado_donqui_league.xlsx"


def find_file_in_repo(filename: str, fallback_keywords: list[str] | None = None) -> Path | None:
    """Busca un archivo en la carpeta de la app, raíz del repo o subcarpetas."""
    app_dir = Path(__file__).resolve().parent
    search_dirs = [
        app_dir,
        app_dir.parent,
        app_dir.parent.parent,
        Path.cwd(),
    ]

    for folder in search_dirs:
        if folder.exists() and folder.is_dir():
            exact = folder / filename
            if exact.is_file():
                return exact

    for folder in search_dirs:
        if folder.exists() and folder.is_dir():
            candidates = sorted(
                [p for p in folder.rglob("*.xlsx") if not p.name.startswith("~$")],
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if fallback_keywords:
                for kw in fallback_keywords:
                    matched = [p for p in candidates if kw.lower() in p.name.lower()]
                    if matched:
                        return matched[0]
            if candidates and not fallback_keywords:
                return candidates[0]

    return None


def formato_eur(valor) -> str:
    if pd.isna(valor):
        return "0 €"
    return f"{int(round(float(valor))):,}".replace(",", ".") + " €"


@st.cache_data(ttl=60)
def load_league_data(source):
    df_orig = pd.read_excel(source, sheet_name="Datos Originales", header=None)

    managers = []
    pts_matrix = {}
    cap_matrix = {}
    ga_matrix = {}
    pac_matrix = {}

    for idx in range(10):
        name = str(df_orig.iloc[5 + idx, 0]).strip()
        raw_pts = df_orig.iloc[5 + idx, 8:25].tolist()

        played_pts = []
        round_labels = []
        for j_i, val in enumerate(raw_pts):
            if pd.notna(val) and str(val).strip() != "":
                played_pts.append(float(val))
                round_labels.append(f"J{j_i + 1}")

        n_j = len(played_pts)
        rem_j = max(0, 17 - n_j)

        cap_b = [
            float(df_orig.iloc[19 + idx, 8 + j]) if pd.notna(df_orig.iloc[19 + idx, 8 + j]) else 0.0
            for j in range(n_j)
        ]
        mult = [
            float(df_orig.iloc[69 + idx, 8 + j]) if pd.notna(df_orig.iloc[69 + idx, 8 + j]) else 0.0
            for j in range(n_j)
        ]
        goals = [
            float(df_orig.iloc[32 + idx, 8 + j]) if pd.notna(df_orig.iloc[32 + idx, 8 + j]) else 0.0
            for j in range(n_j)
        ]
        assists = [
            float(df_orig.iloc[44 + idx, 8 + j]) if pd.notna(df_orig.iloc[44 + idx, 8 + j]) else 0.0
            for j in range(n_j)
        ]
        pac = [
            float(df_orig.iloc[56 + idx, 8 + j]) if pd.notna(df_orig.iloc[56 + idx, 8 + j]) else 0.0
            for j in range(n_j)
        ]

        tot = sum(played_pts)
        cap_round_pts = [round(b * m) for b, m in zip(cap_b, mult)]
        cap_pts = sum(cap_round_pts)
        net_bonus = cap_pts - sum(cap_b)
        no_cap = tot - net_bonus

        avg = np.mean(played_pts) if n_j else 0.0
        med = np.median(played_pts) if n_j else 0.0
        sd = np.std(played_pts, ddof=1) if n_j > 1 else 0.0
        cv = (sd / avg) if avg else 0.0
        last3 = np.mean(played_pts[-3:]) if n_j >= 3 else avg
        last_j = int(played_pts[-1]) if n_j else 0

        ranks = []
        for j in range(n_j):
            col_vals = [
                float(df_orig.iloc[5 + k, 8 + j])
                for k in range(10)
                if pd.notna(df_orig.iloc[5 + k, 8 + j]) and str(df_orig.iloc[5 + k, 8 + j]).strip() != ""
            ]
            ordered = sorted(col_vals, reverse=True)
            ranks.append(ordered.index(played_pts[j]) + 1)

        ga_tot = int(sum(goals) + sum(assists))
        managers.append(
            {
                "Mánager": name,
                "Jornadas": n_j,
                "Puntos Totales": int(tot),
                f"J{n_j}": last_j,
                "Media / J": round(avg, 1),
                "Mediana / J": round(med, 1),
                "DE": round(sd, 1),
                "CV": round(cv, 2),
                "Últ. 3J": round(last3, 1),
                "Bonus Cap.": int(net_bonus),
                "Sin Cap.": int(no_cap),
                "Goles": int(sum(goals)),
                "Asistencias": int(sum(assists)),
                "G+A": ga_tot,
                "Pts / (G+A)": round(tot / ga_tot, 1) if ga_tot else 0.0,
                "PaC": int(sum(pac)),
                "Pos. Media": round(np.mean(ranks), 1) if ranks else 0.0,
                "Victorias J": sum(1 for r in ranks if r == 1),
                "Top 3 J": sum(1 for r in ranks if r <= 3),
                "Proy. Media J17": int(round(tot + avg * rem_j)),
                "Proy. Forma J17": int(round(tot + last3 * rem_j)),
                "Mínima": int(min(played_pts)) if played_pts else 0,
                "Máxima": int(max(played_pts)) if played_pts else 0,
            }
        )

        pts_matrix[name] = dict(zip(round_labels, [int(x) for x in played_pts]))
        cap_matrix[name] = dict(zip(round_labels, cap_round_pts))
        ga_matrix[name] = dict(zip(round_labels, [int(g + a) for g, a in zip(goals, assists)]))
        pac_matrix[name] = dict(zip(round_labels, [int(p) for p in pac]))

    df_cls = (
        pd.DataFrame(managers)
        .sort_values(["Puntos Totales", "Media / J"], ascending=False)
        .reset_index(drop=True)
    )
    df_cls.insert(0, "Pos", df_cls.index + 1)
    leader_pts = df_cls["Puntos Totales"].iloc[0]
    df_cls.insert(3, "Dif. Líder", df_cls["Puntos Totales"] - leader_pts)

    df_pts_j = pd.DataFrame.from_dict(pts_matrix, orient="index").reindex(df_cls["Mánager"])
    df_cap_j = pd.DataFrame.from_dict(cap_matrix, orient="index").reindex(df_cls["Mánager"])
    df_ga_j = pd.DataFrame.from_dict(ga_matrix, orient="index").reindex(df_cls["Mánager"])
    df_pac_j = pd.DataFrame.from_dict(pac_matrix, orient="index").reindex(df_cls["Mánager"])
    return df_cls, df_pts_j, df_cap_j, df_ga_j, df_pac_j


@st.cache_data(ttl=60)
def load_market_data(source):
    xls = pd.ExcelFile(source)
    sheets = xls.sheet_names

    df_resumen = pd.read_excel(xls, sheet_name="Resumen_Managers") if "Resumen_Managers" in sheets else pd.DataFrame()
    df_gasto_dest = pd.read_excel(xls, sheet_name="Gasto_Hacia_Destino") if "Gasto_Hacia_Destino" in sheets else pd.DataFrame()
    df_patrones = pd.read_excel(xls, sheet_name="Patrones_Clausulazos") if "Patrones_Clausulazos" in sheets else pd.DataFrame()
    df_movs = pd.read_excel(xls, sheet_name="Movimientos") if "Movimientos" in sheets else pd.DataFrame()

    if not df_gasto_dest.empty and "comprador" in df_gasto_dest.columns:
        df_gasto_dest = df_gasto_dest.set_index("comprador")

    return df_resumen, df_gasto_dest, df_patrones, df_movs


st.title("⚽ Donqui League — Centro Analítico")
st.caption("Actualizado automáticamente desde los archivos Excel de la liga en el repositorio")

col_top_1, col_top_2 = st.columns([6, 1])
with col_top_2:
    if st.button("🔄 Actualizar", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

excel_path = find_file_in_repo(EXCEL_FILENAME, fallback_keywords=["DQDLC"])
if excel_path is not None:
    liga_source = str(excel_path)
else:
    st.warning(
        f"No se encontró `{EXCEL_FILENAME}` en el repositorio. "
        "Sube el Excel de puntuación aquí para cargarlo al instante:"
    )
    uploaded_liga = st.file_uploader("Sube el Excel de puntuación (.xlsx)", type=["xlsx"], key="up_liga")
    if uploaded_liga is None:
        st.stop()
    liga_source = uploaded_liga

mercado_path = find_file_in_repo(MERCADO_EXCEL_FILENAME, fallback_keywords=["mercado"])
if mercado_path is not None:
    mercado_source = str(mercado_path)
else:
    mercado_source = st.file_uploader(
        f"Opcional: sube `{MERCADO_EXCEL_FILENAME}` si aún no está en GitHub",
        type=["xlsx"],
        key="up_mercado",
    )

df_cls, df_pts_j, df_cap_j, df_ga_j, df_pac_j = load_league_data(liga_source)
current_round = int(df_cls["Jornadas"].max())

df_resumen_m, df_gasto_dest, df_patrones_c, df_movs_m = (
    load_market_data(mercado_source) if mercado_source is not None else (pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
)

st.sidebar.header("Filtros de análisis")
selected_managers = st.sidebar.multiselect(
    "Seleccionar mánagers",
    options=df_cls["Mánager"].tolist(),
    default=df_cls["Mánager"].tolist(),
)
if not selected_managers:
    selected_managers = df_cls["Mánager"].tolist()

all_rounds = df_pts_j.columns.tolist()
selected_rounds = st.sidebar.multiselect(
    "Jornadas a mostrar",
    options=all_rounds,
    default=all_rounds,
)
if not selected_rounds:
    selected_rounds = all_rounds

leader = df_cls.iloc[0]
top_ga = df_cls.sort_values("G+A", ascending=False).iloc[0]
most_consistent = df_cls.sort_values("CV", ascending=True).iloc[0]
hottest = df_cls.sort_values("Últ. 3J", ascending=False).iloc[0]

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Jornada actual", f"J{current_round} / J17", f"{17 - current_round} restantes")
k2.metric("Líder", leader["Mánager"], f"{leader['Puntos Totales']} pts")
k3.metric("Mejor racha (3J)", hottest["Mánager"], f"{hottest['Últ. 3J']} media")
k4.metric("Más regular (CV)", most_consistent["Mánager"], f"CV {most_consistent['CV']}")
k5.metric("Top G+A", top_ga["Mánager"], f"{top_ga['G+A']} contribuciones")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "🏆 Clasificación y Métricas",
        "📈 Evolución por Jornada",
        "🎯 Proyección J17",
        "🕵️ Ficha por Mánager",
        "💸 Mercado y Clausulazos",
    ]
)

with tab1:
    view_cls = df_cls[df_cls["Mánager"].isin(selected_managers)]
    st.dataframe(view_cls, use_container_width=True, hide_index=True)

    c_left, c_right = st.columns(2)
    with c_left:
        fig_bar = px.bar(
            view_cls.sort_values("Puntos Totales", ascending=True),
            x="Puntos Totales",
            y="Mánager",
            orientation="h",
            text="Puntos Totales",
            color="Media / J",
            color_continuous_scale="Tealgrn",
            title=f"Puntos Totales Acumulados (J1–J{current_round})",
        )
        fig_bar.update_traces(textposition="outside")
        fig_bar.update_layout(height=420, margin=dict(l=10, r=20, t=45, b=10))
        st.plotly_chart(fig_bar, use_container_width=True)

    with c_right:
        fig_scatter = px.scatter(
            view_cls,
            x="Media / J",
            y="CV",
            size="Top 3 J",
            color="Mánager",
            text="Mánager",
            title="Regularidad vs. Rendimiento Medio (menor CV = más constante)",
            labels={"CV": "Coeficiente de Variación (DE / Media)"},
        )
        fig_scatter.update_traces(textposition="top center")
        fig_scatter.update_layout(height=420, showlegend=False, margin=dict(l=10, r=20, t=45, b=10))
        st.plotly_chart(fig_scatter, use_container_width=True)

with tab2:
    sub_pts = df_pts_j.loc[selected_managers, selected_rounds]
    df_melt = sub_pts.reset_index().melt(
        id_vars=sub_pts.index.name or "Mánager",
        var_name="Jornada",
        value_name="Puntos",
    )
    df_melt.rename(columns={sub_pts.index.name or "Mánager": "Mánager"}, inplace=True)

    fig_line = px.line(
        df_melt,
        x="Jornada",
        y="Puntos",
        color="Mánager",
        markers=True,
        title="Puntuación por Jornada",
    )
    fig_line.update_layout(height=420, hovermode="x unified")
    st.plotly_chart(fig_line, use_container_width=True)

    fig_heat = px.imshow(
        sub_pts,
        text_auto=True,
        aspect="auto",
        color_continuous_scale="Blues",
        title="Mapa de Calor de Puntos por Jornada",
    )
    fig_heat.update_layout(height=380)
    st.plotly_chart(fig_heat, use_container_width=True)

with tab3:
    view_proj = df_cls[df_cls["Mánager"].isin(selected_managers)].copy()
    proj_long = view_proj.melt(
        id_vars=["Mánager"],
        value_vars=["Puntos Totales", "Proy. Media J17", "Proy. Forma J17"],
        var_name="Escenario",
        value_name="Puntos",
    )
    fig_proj = px.bar(
        proj_long,
        x="Mánager",
        y="Puntos",
        color="Escenario",
        barmode="group",
        text_auto=True,
        title="Puntos Actuales vs. Proyección a J17 (Media vs. Últimas 3 Jornadas)",
    )
    fig_proj.update_layout(height=450, xaxis_tickangle=-25)
    st.plotly_chart(fig_proj, use_container_width=True)

    st.dataframe(
        view_proj[["Pos", "Mánager", "Puntos Totales", "Media / J", "Últ. 3J", "Proy. Media J17", "Proy. Forma J17"]],
        use_container_width=True,
        hide_index=True,
    )

with tab4:
    chosen = st.selectbox("Elige un mánager", options=df_cls["Mánager"].tolist())
    row = df_cls[df_cls["Mánager"] == chosen].iloc[0]

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Puesto", f"#{int(row['Pos'])}")
    m2.metric("Puntos Totales", f"{int(row['Puntos Totales'])}")
    m3.metric("Media / Mediana", f"{row['Media / J']} / {row['Mediana / J']}")
    m4.metric("Últ. 3J (Forma)", f"{row['Últ. 3J']}")
    m5.metric("G+A / PaC", f"{int(row['G+A'])} / {int(row['PaC'])}")
    m6.metric("Pos. Media / Top 3", f"{row['Pos. Media']} / {int(row['Top 3 J'])}")

    r_cols = st.columns(3)
    with r_cols[0]:
        s_pts = pd.Series(df_pts_j.loc[chosen, selected_rounds], name="Puntos")
        fig_m = px.bar(s_pts, x=s_pts.index, y="Puntos", text_auto=True, title=f"Puntos por jornada — {chosen}")
        fig_m.update_layout(height=300, showlegend=False)
        st.plotly_chart(fig_m, use_container_width=True)

    with r_cols[1]:
        s_cap = pd.Series(df_cap_j.loc[chosen, selected_rounds], name="Capitán")
        fig_c = px.bar(s_cap, x=s_cap.index, y="Capitán", text_auto=True, title=f"Puntos capitán — {chosen}", color_discrete_sequence=["#0F766E"])
        fig_c.update_layout(height=300, showlegend=False)
        st.plotly_chart(fig_c, use_container_width=True)

    with r_cols[2]:
        df_of = pd.DataFrame({
            "G+A": df_ga_j.loc[chosen, selected_rounds],
            "PaC": df_pac_j.loc[chosen, selected_rounds],
        })
        fig_o = px.bar(df_of, x=df_of.index, y=["G+A", "PaC"], barmode="group", title=f"Ofensiva (G+A) y PaC — {chosen}")
        fig_o.update_layout(height=300)
        st.plotly_chart(fig_o, use_container_width=True)

with tab5:
    st.subheader("💸 Registro de Compras, Ventas y Clausulazos")

    if df_resumen_m.empty and df_movs_m.empty:
        st.info(
            f"Sube o añade `{MERCADO_EXCEL_FILENAME}` al repositorio de GitHub para ver "
            "el desglose de propensión de compra, clausulazos y patrones entre mánagers."
        )
    else:
        total_ops = len(df_movs_m) if not df_movs_m.empty else 0
        df_claus_all = df_movs_m[df_movs_m["tipo"] == "CLAUSULAZO"] if (not df_movs_m.empty and "tipo" in df_movs_m.columns) else pd.DataFrame()
        total_claus_eur = int(df_claus_all["importe"].sum()) if not df_claus_all.empty else 0
        top_gasto = df_resumen_m.sort_values("Gasto_Total_EUR", ascending=False).iloc[0] if not df_resumen_m.empty else None
        top_patron = df_patrones_c.iloc[0] if not df_patrones_c.empty else None

        mk1, mk2, mk3, mk4 = st.columns(4)
        mk1.metric("Movimientos registrados", f"{total_ops}")
        mk2.metric("Clausulazos totales", f"{len(df_claus_all)}", formato_eur(total_claus_eur))
        mk3.metric(
            "Mayor inversión",
            top_gasto["Manager"] if top_gasto is not None else "—",
            formato_eur(top_gasto["Gasto_Total_EUR"]) if top_gasto is not None else "0 €",
        )
        mk4.metric(
            "Dúo clausulador top",
            f"{top_patron['comprador']} ➔ {top_patron['vendedor']}" if top_patron is not None else "—",
            f"{int(top_patron['Veces_Clausulado'])} veces" if top_patron is not None else "0 veces",
        )

        if not df_resumen_m.empty:
            st.markdown("### 📊 Propensión de Compra, Ventas y Clausulazos por Mánager")
            res_view = df_resumen_m.copy()
            if "Manager" in res_view.columns:
                res_filtered = res_view[res_view["Manager"].isin(selected_managers)].copy()
                if not res_filtered.empty:
                    res_view = res_filtered

            res_display = res_view.copy()
            cols_eur = [c for c in res_display.columns if c.endswith("_EUR")]
            for c in cols_eur:
                res_display[c] = res_display[c].apply(formato_eur)

            st.dataframe(res_display, use_container_width=True, hide_index=True)

            if {"Manager", "Gasto_Liga_EUR", "Gasto_Managers_EUR"}.issubset(res_view.columns):
                fig_gasto_origen = px.bar(
                    res_view,
                    x="Manager",
                    y=["Gasto_Liga_EUR", "Gasto_Managers_EUR"],
                    barmode="stack",
                    title="Gasto por Origen: Fantasy MARCA (Liga) vs. Otros Mánagers",
                    labels={"value": "Importe (€)", "variable": "Origen"},
                )
                fig_gasto_origen.update_layout(height=380, xaxis_tickangle=-20)
                st.plotly_chart(fig_gasto_origen, use_container_width=True)

        st.divider()

        col_m_left, col_m_right = st.columns(2)

        with col_m_left:
            st.markdown("### 🔥 Patrones de Clausulazos")
            if not df_patrones_c.empty:
                pat_view = df_patrones_c.copy()
                if "comprador" in pat_view.columns:
                    pat_sub = pat_view[pat_view["comprador"].isin(selected_managers)].copy()
                    if not pat_sub.empty:
                        pat_view = pat_sub
                pat_disp = pat_view.copy()
                for c in ["Total_Pagado_EUR", "Media_Clausula_EUR"]:
                    if c in pat_disp.columns:
                        pat_disp[c] = pat_disp[c].apply(formato_eur)
                st.dataframe(pat_disp, use_container_width=True, hide_index=True)
            else:
                st.info("No hay clausulazos registrados en el archivo actual.")

        with col_m_right:
            st.markdown("### 🗺️ Gasto Hacia Cada Destino")
            if not df_gasto_dest.empty:
                gasto_sub = df_gasto_dest.loc[df_gasto_dest.index.isin(selected_managers)]
                if gasto_sub.empty:
                    gasto_sub = df_gasto_dest
                fig_dest = px.imshow(
                    gasto_sub,
                    text_auto=True,
                    aspect="auto",
                    color_continuous_scale="YlOrRd",
                    title="Matriz de Inversión (Comprador ➔ Vendedor / Liga)",
                )
                fig_dest.update_layout(height=420)
                st.plotly_chart(fig_dest, use_container_width=True)
            else:
                st.info("No hay matriz de gasto hacia destino disponible.")

        if not df_movs_m.empty:
            st.divider()
            st.markdown("### 📋 Histórico de Movimientos")
            f1, f2, f3 = st.columns(3)
            tipos_disp = sorted(df_movs_m["tipo"].dropna().unique().tolist()) if "tipo" in df_movs_m.columns else []
            with f1:
                tipos_sel = st.multiselect("Filtrar por tipo", options=tipos_disp, default=tipos_disp)
            with f2:
                texto_busqueda = st.text_input("Buscar jugador o mánager", placeholder="Ej. Adeyemi, Donqui...")
            with f3:
                solo_managers_sel = st.checkbox("Limitar a mánagers filtrados en barra lateral", value=False)

            movs_filt = df_movs_m.copy()
            if tipos_sel and "tipo" in movs_filt.columns:
                movs_filt = movs_filt[movs_filt["tipo"].isin(tipos_sel)]
            if solo_managers_sel:
                movs_filt = movs_filt[
                    movs_filt["comprador"].isin(selected_managers) | movs_filt["vendedor"].isin(selected_managers)
                ]
            if texto_busqueda.strip():
                q = texto_busqueda.strip().lower()
                mask = pd.Series(False, index=movs_filt.index)
                for col in ["jugador", "vendedor", "comprador", "tipo"]:
                    if col in movs_filt.columns:
                        mask = mask | movs_filt[col].astype(str).str.lower().str.contains(q, na=False)
                movs_filt = movs_filt[mask]

            movs_disp = movs_filt.copy()
            if "importe" in movs_disp.columns:
                movs_disp["importe_eur"] = movs_disp["importe"].apply(formato_eur)

            st.dataframe(movs_disp, use_container_width=True, hide_index=True)
