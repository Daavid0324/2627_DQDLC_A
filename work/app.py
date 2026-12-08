from pathlib import Path
import unicodedata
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


MANAGER_ALIASES = {
    "bep mascaro": "Bep Mascaró",
    "bep": "Bep Mascaró",
    "alejandretee.16z": "Alejandretee.16z",
    "alejandrete": "Alejandretee.16z",
    "david": "Daavid0324",
    "daavid0324": "Daavid0324",
    "xdecano": "Xdecano89",
    "xdecano89": "Xdecano89",
    "jmsaenzrueda": "jmsaenzrueda",
    "donqui": "Donqui",
    "xoseliki": "Xoseliki",
    "fanaka": "Fanaka",
    "juanjo": "Juanjo",
    "kikeslot": "Kikeslot",
}


def _norm_manager_key(valor) -> str:
    if pd.isna(valor):
        return ""
    sin_acentos = "".join(
        ch for ch in unicodedata.normalize("NFKD", str(valor))
        if not unicodedata.combining(ch)
    )
    return " ".join(sin_acentos.strip().lower().split())


def normalizar_manager(valor, display_by_key: dict[str, str] | None = None) -> str:
    raw = "" if pd.isna(valor) else str(valor).strip()
    if not raw:
        return ""
    clave = _norm_manager_key(raw)
    if clave == "fantasy marca":
        return "Fantasy MARCA"
    canon = MANAGER_ALIASES.get(clave, raw)
    canon_key = _norm_manager_key(canon)
    if display_by_key and canon_key in display_by_key:
        return display_by_key[canon_key]
    return canon


def obtener_principales_socios(
    manager: str,
    df_gasto: pd.DataFrame,
    display_by_key: dict[str, str] | None = None,
) -> tuple[str, str]:
    """Devuelve (compra_mas_a, vende_mas_a) entre mánagers excluyendo Fantasy MARCA."""
    if df_gasto.empty:
        return "—", "—"

    gasto_norm = df_gasto.copy()
    gasto_norm.index = [normalizar_manager(idx, display_by_key) for idx in gasto_norm.index]
    gasto_norm.columns = [normalizar_manager(col, display_by_key) for col in gasto_norm.columns]
    gasto_num = gasto_norm.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    gasto_num = gasto_num.groupby(level=0).sum().T.groupby(level=0).sum().T

    mgr_canon = normalizar_manager(manager, display_by_key)
    managers_cols = [c for c in gasto_num.columns if _norm_manager_key(c) != "fantasy marca"]
    managers_rows = [r for r in gasto_num.index if _norm_manager_key(r) != "fantasy marca"]

    compra_txt = "—"
    if mgr_canon in gasto_num.index and managers_cols:
        s_compras = gasto_num.loc[mgr_canon, managers_cols]
        top_vendedor = s_compras.idxmax()
        val_compra = float(s_compras.loc[top_vendedor])
        if val_compra > 0:
            compra_txt = f"{top_vendedor} ({formato_eur(val_compra)})"

    venta_txt = "—"
    if mgr_canon in gasto_num.columns and managers_rows:
        s_ventas = gasto_num.loc[managers_rows, mgr_canon]
        top_comprador = s_ventas.idxmax()
        val_venta = float(s_ventas.loc[top_comprador])
        if val_venta > 0:
            venta_txt = f"{top_comprador} ({formato_eur(val_venta)})"

    return compra_txt, venta_txt


@st.cache_data(ttl=60)
def load_league_data(source):
    df_orig = pd.read_excel(source, sheet_name="Datos Originales", header=None)

    managers = []
    pts_matrix = {}
    cap_matrix = {}
    cap_base_matrix = {}
    cap_mult_matrix = {}
    ga_matrix = {}
    pac_matrix = {}
    rank_matrix = {}

    for idx in range(10):
        name = normalizar_manager(str(df_orig.iloc[5 + idx, 0]).strip())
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
        aporte_cap_pct = round((cap_pts / tot) * 100, 1) if tot else 0.0

        veces_x3 = sum(1 for m in mult if m == 3.0)
        veces_x2 = sum(1 for m in mult if m == 2.0)
        veces_x15 = sum(1 for m in mult if m == 1.5)
        mult_promedio = round(float(np.mean(mult)), 2) if n_j else 0.0
        efectividad_cap = round(cap_pts / n_j, 1) if n_j else 0.0
        capitanes_top = sum(1 for b in cap_b if b >= 5.0)
        max_cap_j = int(max(cap_round_pts)) if cap_round_pts else 0
        min_cap_j = int(min(cap_round_pts)) if cap_round_pts else 0

        avg = np.mean(played_pts) if n_j else 0.0
        med = np.median(played_pts) if n_j else 0.0
        sd = np.std(played_pts, ddof=1) if n_j > 1 else 0.0
        cv = (sd / avg) if avg else 0.0
        last3 = np.mean(played_pts[-3:]) if n_j >= 3 else avg
        last5 = np.mean(played_pts[-5:]) if n_j >= 5 else avg

        if n_j >= 3:
            pendiente_3j = float(np.polyfit([1, 2, 3], played_pts[-3:], 1)[0])
        elif n_j == 2:
            pendiente_3j = float(played_pts[-1] - played_pts[-2])
        else:
            pendiente_3j = 0.0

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
                "Promedio / Jornada": round(avg, 1),
                "Mediana / J": round(med, 1),
                "DE": round(sd, 1),
                "CV": round(cv, 2),
                "Últimas 3 Jornadas": round(last3, 1),
                "Últimas 5 Jornadas": round(last5, 1),
                "Tendencia Últ. 3J": round(pendiente_3j, 1),
                "Puntos Capitán": int(cap_pts),
                "Base Capitán": int(sum(cap_b)),
                "Bonus Neto Cap.": int(net_bonus),
                "% Aporte Cap.": aporte_cap_pct,
                "Efectividad Cap. (Pts/J)": efectividad_cap,
                "Mult. Promedio": mult_promedio,
                "Veces x3": veces_x3,
                "Veces x2": veces_x2,
                "Veces x1,5": veces_x15,
                "Capitanes Top (≥5 base)": capitanes_top,
                "Máx. Cap. J": max_cap_j,
                "Mín. Cap. J": min_cap_j,
                "Puntos Sin Cap.": int(no_cap),
                "Goles": int(sum(goals)),
                "Asistencias": int(sum(assists)),
                "G+A": ga_tot,
                "Pts / (G+A)": round(tot / ga_tot, 1) if ga_tot else 0.0,
                "PaC": int(sum(pac)),
                "Pos. Media": round(np.mean(ranks), 1) if ranks else 0.0,
                "Victorias J": sum(1 for r in ranks if r == 1),
                "Top 3 J": sum(1 for r in ranks if r <= 3),
                "Proyección Media": int(round(tot + avg * rem_j)),
                "Proyección Forma": int(round(tot + last3 * rem_j)),
                "Mínima": int(min(played_pts)) if played_pts else 0,
                "Máxima": int(max(played_pts)) if played_pts else 0,
            }
        )

        pts_matrix[name] = dict(zip(round_labels, [int(x) for x in played_pts]))
        cap_matrix[name] = dict(zip(round_labels, cap_round_pts))
        cap_base_matrix[name] = dict(zip(round_labels, [int(b) for b in cap_b]))
        cap_mult_matrix[name] = dict(zip(round_labels, mult))
        ga_matrix[name] = dict(zip(round_labels, [int(g + a) for g, a in zip(goals, assists)]))
        pac_matrix[name] = dict(zip(round_labels, [int(p) for p in pac]))
        rank_matrix[name] = dict(zip(round_labels, ranks))

    df_cls = (
        pd.DataFrame(managers)
        .sort_values(["Puntos Totales", "Promedio / Jornada"], ascending=False)
        .reset_index(drop=True)
    )
    df_cls.insert(0, "Posición", df_cls.index + 1)
    leader_pts = df_cls["Puntos Totales"].iloc[0]
    df_cls.insert(2, "Diferencia del Líder", df_cls["Puntos Totales"] - leader_pts)

    orden = df_cls["Mánager"]
    df_pts_j = pd.DataFrame.from_dict(pts_matrix, orient="index").reindex(orden)
    df_cap_j = pd.DataFrame.from_dict(cap_matrix, orient="index").reindex(orden)
    df_cap_base_j = pd.DataFrame.from_dict(cap_base_matrix, orient="index").reindex(orden)
    df_cap_mult_j = pd.DataFrame.from_dict(cap_mult_matrix, orient="index").reindex(orden)
    df_ga_j = pd.DataFrame.from_dict(ga_matrix, orient="index").reindex(orden)
    df_pac_j = pd.DataFrame.from_dict(pac_matrix, orient="index").reindex(orden)
    df_rank_j = pd.DataFrame.from_dict(rank_matrix, orient="index").reindex(orden)

    return (
        df_cls,
        df_pts_j,
        df_cap_j,
        df_cap_base_j,
        df_cap_mult_j,
        df_ga_j,
        df_pac_j,
        df_rank_j,
    )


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


def generar_perfil_y_curiosidad(
    row: pd.Series,
    df_cls: pd.DataFrame,
    df_pts_j: pd.DataFrame,
    df_resumen_m: pd.DataFrame,
    df_movs_m: pd.DataFrame,
) -> tuple[str, str]:
    """Construye automáticamente el resumen del transcurso de la liga y un dato curioso del mánager."""
    nombre = row["Mánager"]
    pos = int(row["Posición"])
    pts = int(row["Puntos Totales"])
    dif = int(row["Diferencia del Líder"])
    avg = row["Promedio / Jornada"]
    last3 = row["Últimas 3 Jornadas"]
    tend = row["Tendencia Últ. 3J"]
    goles = int(row["Goles"])
    asist = int(row["Asistencias"])
    pac = int(row["PaC"])
    victorias = int(row["Victorias J"])
    top3 = int(row["Top 3 J"])
    bonus_cap = int(row["Bonus Neto Cap."])

    if pos == 1:
        situacion = f"lidera la clasificación con {pts} puntos"
    else:
        situacion = f"ocupa la {pos}ª posición con {pts} puntos ({dif} respecto al líder)"

    if tend >= 5:
        racha = f"llega en plena escalada (+{tend} pts/jornada en las últimas 3J, con una media reciente de {last3})"
    elif tend <= -5:
        racha = f"atraviesa un bache de puntuación ({tend} pts/jornada en las últimas 3J, bajando a {last3} frente a su media global de {avg})"
    else:
        racha = f"mantiene una línea estable en las últimas 3 jornadas ({last3} pts de media frente a {avg} global)"

    resumen = (
        f"**{nombre}** {situacion} y {racha}. "
        f"En lo que va de campeonato suma **{victorias} victorias de jornada** y **{top3} podios (Top 3)**, "
        f"apoyado en **{goles} goles**, **{asist} asistencias** y **{pac} puntos PaC**, "
        f"con un impacto neto de **{bonus_cap:+d} puntos** gracias a la elección de capitán."
    )

    curiosidades = []

    if nombre == df_cls.sort_values("CV", ascending=True).iloc[0]["Mánager"]:
        curiosidades.append(f"Es el mánager más regular de toda la liga (CV de {row['CV']}), prácticamente sin altibajos entre jornadas.")
    elif nombre == df_cls.sort_values("CV", ascending=False).iloc[0]["Mánager"]:
        curiosidades.append(f"Es el perfil más imprevisible del campeonato (CV de {row['CV']}): alterna picos de {int(row['Máxima'])} pts con mínimos de {int(row['Mínima'])} pts.")

    if nombre == df_cls.sort_values("Bonus Neto Cap.", ascending=False).iloc[0]["Mánager"]:
        curiosidades.append(f"Nadie exprime mejor el brazalete que él: lidera la liga en bonus neto de capitán con +{bonus_cap} puntos.")

    if nombre == df_cls.sort_values("G+A", ascending=False).iloc[0]["Mánager"]:
        curiosidades.append(f"Su plantilla es la más ofensiva del torneo: encabeza el ranking combinado de Goles + Asistencias con {goles + asist} intervenciones directas.")

    if nombre in df_pts_j.index:
        serie_j = df_pts_j.loc[nombre].dropna()
        if not serie_j.empty:
            j_max = serie_j.idxmax()
            v_max = int(serie_j.max())
            j_min = serie_j.idxmin()
            v_min = int(serie_j.min())
            curiosidades.append(f"Su techo en una jornada fue en **{j_max}** ({v_max} pts) y su suelo en **{j_min}** ({v_min} pts).")

    if not df_resumen_m.empty and "Manager" in df_resumen_m.columns:
        fm = df_resumen_m[df_resumen_m["Manager"].apply(normalizar_manager) == normalizar_manager(nombre)]
        if not fm.empty:
            rm = fm.iloc[0]
            claus_pag = int(rm.get("Clausulazos_Pagados_Num", 0))
            claus_rec = int(rm.get("Clausulazos_Recibidos_Num", 0))
            saldo = rm.get("Saldo_Traspasos_Neto_EUR", 0)
            if claus_pag == 0 and claus_rec > 0:
                curiosidades.append(f"No ha pagado ni un solo clausulazo en toda la temporada, pero le han robado {claus_rec} jugadores por cláusula.")
            elif claus_pag > claus_rec and claus_pag >= 8:
                curiosidades.append(f"Perfil tiburón de mercado: ha ejecutado {claus_pag} clausulazos frente a {claus_rec} sufridos.")
            elif saldo > 50_000_000:
                curiosidades.append(f"Es el rey de la caja: mantiene un superávit neto en traspasos de {formato_eur(saldo)}.")

    if not df_movs_m.empty and "comprador" in df_movs_m.columns and "importe" in df_movs_m.columns:
        compras_m = df_movs_m[df_movs_m["comprador"].apply(normalizar_manager) == normalizar_manager(nombre)]
        if not compras_m.empty:
            fichaje_caro = compras_m.sort_values("importe", ascending=False).iloc[0]
            curiosidades.append(
                f"Su fichaje más caro registrado es **{fichaje_caro['jugador']}** por **{formato_eur(fichaje_caro['importe'])}** ({fichaje_caro['tipo']})."
            )

    dato_curioso = " ".join(curiosidades[:2]) if curiosidades else f"Su mejor registro en una sola jornada alcanza los {int(row['Máxima'])} puntos."
    return resumen, dato_curioso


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

(
    df_cls,
    df_pts_j,
    df_cap_j,
    df_cap_base_j,
    df_cap_mult_j,
    df_ga_j,
    df_pac_j,
    df_rank_j,
) = load_league_data(liga_source)
current_round = int(df_cls["Jornadas"].max())

df_resumen_m, df_gasto_dest, df_patrones_c, df_movs_m = (
    load_market_data(mercado_source)
    if mercado_source is not None
    else (pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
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
hottest = df_cls.sort_values("Últimas 3 Jornadas", ascending=False).iloc[0]

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Jornada actual", f"J{current_round} / J17", f"{17 - current_round} restantes")
k2.metric("Líder", leader["Mánager"], f"{leader['Puntos Totales']} pts")
k3.metric("Mejor racha (3J)", hottest["Mánager"], f"{hottest['Últimas 3 Jornadas']} media")
k4.metric("Más regular (CV)", most_consistent["Mánager"], f"CV {most_consistent['CV']}")
k5.metric("Top G+A", top_ga["Mánager"], f"{top_ga['G+A']} contribuciones")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    [
        "🏆 Clasificación y Métricas",
        "📈 Evolución por Jornada",
        "🎯 Proyección",
        "🕵️ Ficha por Mánager",
        "💸 Mercado y Clausulazos",
        "©️ Capitanes y Métricas Extra",
    ]
)

# ---------------------------------------------------------------------------
# MENÚ 1: CLASIFICACIÓN Y MÉTRICAS
# ---------------------------------------------------------------------------
with tab1:
    cols_clasificacion = [
        "Posición",
        "Mánager",
        "Diferencia del Líder",
        "Puntos Totales",
        "Promedio / Jornada",
        "Últimas 3 Jornadas",
        "Goles",
        "Asistencias",
        "PaC",
    ]
    view_cls = df_cls[df_cls["Mánager"].isin(selected_managers)].copy()
    st.dataframe(view_cls[cols_clasificacion], use_container_width=True, hide_index=True)

    c_left, c_right = st.columns(2)
    with c_left:
        fig_bar = px.bar(
            view_cls.sort_values("Puntos Totales", ascending=True),
            x="Puntos Totales",
            y="Mánager",
            orientation="h",
            text="Puntos Totales",
            color="Promedio / Jornada",
            color_continuous_scale="Tealgrn",
            title=f"Puntos Totales Acumulados (J1–J{current_round})",
        )
        fig_bar.update_traces(textposition="outside")
        fig_bar.update_layout(height=420, margin=dict(l=10, r=20, t=45, b=10))
        st.plotly_chart(fig_bar, use_container_width=True)

    with c_right:
        fig_scatter = px.scatter(
            view_cls,
            x="Promedio / Jornada",
            y="CV",
            size="Top 3 J",
            color="Mánager",
            text="Mánager",
            title="Regularidad vs. Rendimiento (menor CV = más constante)",
            labels={"CV": "Coeficiente de Variación (DE / Media)"},
        )
        fig_scatter.update_traces(textposition="top center")
        fig_scatter.update_layout(height=420, showlegend=False, margin=dict(l=10, r=20, t=45, b=10))
        st.plotly_chart(fig_scatter, use_container_width=True)

# ---------------------------------------------------------------------------
# MENÚ 2: EVOLUCIÓN POR JORNADA
# ---------------------------------------------------------------------------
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
        title="Mapa de Calor por Puntos",
    )
    fig_heat.update_layout(height=380)
    st.plotly_chart(fig_heat, use_container_width=True)

# ---------------------------------------------------------------------------
# MENÚ 3: PROYECCIÓN
# ---------------------------------------------------------------------------
with tab3:
    view_proj = df_cls[df_cls["Mánager"].isin(selected_managers)].copy()
    proj_long = view_proj.melt(
        id_vars=["Mánager"],
        value_vars=["Puntos Totales", "Proyección Media", "Proyección Forma"],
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
        title="Puntos Actuales vs. Proyección Final (Media vs. Forma)",
    )
    fig_proj.update_layout(height=450, xaxis_tickangle=-25)
    st.plotly_chart(fig_proj, use_container_width=True)

    cols_proyeccion = [
        "Posición",
        "Mánager",
        "Puntos Totales",
        "Últimas 3 Jornadas",
        "Últimas 5 Jornadas",
        "Tendencia Últ. 3J",
        "Proyección Media",
        "Proyección Forma",
    ]
    st.dataframe(
        view_proj[cols_proyeccion],
        use_container_width=True,
        hide_index=True,
    )

# ---------------------------------------------------------------------------
# MENÚ 4: FICHA POR MÁNAGER
# ---------------------------------------------------------------------------
with tab4:
    chosen = st.selectbox("Elige un mánager", options=df_cls["Mánager"].tolist())
    row = df_cls[df_cls["Mánager"] == chosen].iloc[0]

    resumen_texto, curioso_texto = generar_perfil_y_curiosidad(row, df_cls, df_pts_j, df_resumen_m, df_movs_m)
    info_c1, info_c2 = st.columns([3, 2])
    with info_c1:
        st.info(f"📋 **Resumen del transcurso:** {resumen_texto}")
    with info_c2:
        st.success(f"💡 **Dato curioso:** {curioso_texto}")

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Puesto", f"#{int(row['Posición'])}")
    m2.metric("Puntos Totales", f"{int(row['Puntos Totales'])}")
    m3.metric("Media / Mediana", f"{row['Promedio / Jornada']} / {row['Mediana / J']}")
    m4.metric("Últimas 3J (Forma)", f"{row['Últimas 3 Jornadas']}")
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
        fig_c = px.bar(
            s_cap,
            x=s_cap.index,
            y="Capitán",
            text_auto=True,
            title=f"Puntos capitán — {chosen}",
            color_discrete_sequence=["#0F766E"],
        )
        fig_c.update_layout(height=300, showlegend=False)
        st.plotly_chart(fig_c, use_container_width=True)

    with r_cols[2]:
        df_of = pd.DataFrame(
            {
                "G+A": df_ga_j.loc[chosen, selected_rounds],
                "PaC": df_pac_j.loc[chosen, selected_rounds],
            }
        )
        fig_o = px.bar(df_of, x=df_of.index, y=["G+A", "PaC"], barmode="group", title=f"Ofensiva (G+A) y PaC — {chosen}")
        fig_o.update_layout(height=300)
        st.plotly_chart(fig_o, use_container_width=True)

# ---------------------------------------------------------------------------
# MENÚ 5: MERCADO Y CLAUSULAZOS (SIMPLIFICADO)
# ---------------------------------------------------------------------------
with tab5:
    if df_resumen_m.empty:
        st.info(
            f"Sube o añade `{MERCADO_EXCEL_FILENAME}` al repositorio de GitHub para ver "
            "el balance de gasto e ingresos, el perfil de cada mánager y la matriz de inversión."
        )
    else:
        st.subheader("💶 Balance Económico y Perfil de Mánager")

        display_by_key = {_norm_manager_key(m): str(m).strip() for m in df_cls["Mánager"].tolist()}
        selected_keys = {_norm_manager_key(m) for m in selected_managers}

        res_base = df_resumen_m.copy()
        if "Manager" in res_base.columns:
            res_base["Manager_Norm"] = res_base["Manager"].apply(
                lambda m: normalizar_manager(m, display_by_key)
            )
            res_filt = res_base[
                res_base["Manager_Norm"].apply(lambda m: _norm_manager_key(m) in selected_keys)
            ].copy()
            if not res_filt.empty:
                res_base = res_filt

        principales_socios = res_base["Manager_Norm"].apply(
            lambda m: obtener_principales_socios(str(m), df_gasto_dest, display_by_key)
        )
        res_base["Compra_Mas_A"] = [x[0] for x in principales_socios]
        res_base["Vende_Mas_A"] = [x[1] for x in principales_socios]

        tabla_mercado = pd.DataFrame(
            {
                "Mánager": res_base["Manager_Norm"],
                "Tipo de Mánager": res_base["Propension_Compra"],
                "Compra más a": res_base["Compra_Mas_A"],
                "Vende más a": res_base["Vende_Mas_A"],
                "Gasto Total": res_base["Gasto_Total_EUR"].apply(formato_eur),
                "Ingresos Totales": res_base["Ingresos_Ventas_Total_EUR"].apply(formato_eur),
                "Diferencia (Ingresos - Gasto)": res_base["Saldo_Traspasos_Neto_EUR"].apply(formato_eur),
                "Gasto en Liga": res_base["Gasto_Liga_EUR"].apply(formato_eur),
                "Gasto en Mánagers": res_base["Gasto_Managers_EUR"].apply(formato_eur),
            }
        )
        st.dataframe(tabla_mercado, use_container_width=True, hide_index=True)

        c_m1, c_m2 = st.columns(2)
        with c_m1:
            fig_gasto_ingreso = px.bar(
                res_base,
                x="Manager_Norm",
                y=["Gasto_Total_EUR", "Ingresos_Ventas_Total_EUR"],
                barmode="group",
                title="Gasto Total vs. Ingresos Totales por Mánager",
                labels={"value": "Euros (€)", "variable": "Concepto", "Manager_Norm": "Mánager"},
            )
            fig_gasto_ingreso.update_layout(height=380, xaxis_tickangle=-25)
            st.plotly_chart(fig_gasto_ingreso, use_container_width=True)

        with c_m2:
            fig_liga_mgr = px.bar(
                res_base,
                x="Manager_Norm",
                y=["Gasto_Liga_EUR", "Gasto_Managers_EUR"],
                barmode="stack",
                title="Distribución del Gasto: Liga vs. Mánagers",
                labels={"value": "Euros (€)", "variable": "Destino", "Manager_Norm": "Mánager"},
            )
            fig_liga_mgr.update_layout(height=380, xaxis_tickangle=-25)
            st.plotly_chart(fig_liga_mgr, use_container_width=True)

        st.divider()
        st.subheader("🗺️ Matriz de Inversión entre Todos los Mánagers")

        if not df_gasto_dest.empty:
            matriz_norm = df_gasto_dest.copy()
            matriz_norm.index = [normalizar_manager(idx, display_by_key) for idx in matriz_norm.index]
            matriz_norm.columns = [normalizar_manager(col, display_by_key) for col in matriz_norm.columns]
            matriz_norm = matriz_norm.apply(pd.to_numeric, errors="coerce").fillna(0.0)
            matriz_norm = matriz_norm.groupby(level=0).sum().T.groupby(level=0).sum().T

            todos_los_managers = [
                normalizar_manager(m, display_by_key) for m in df_resumen_m["Manager"].tolist()
            ]
            cols_managers = [m for m in todos_los_managers if m in matriz_norm.columns]
            matriz_completa = matriz_norm.reindex(index=todos_los_managers, columns=cols_managers, fill_value=0)

            fig_matriz = px.imshow(
                matriz_completa / 1_000_000,
                text_auto=".1f",
                aspect="auto",
                color_continuous_scale="YlOrRd",
                labels={"x": "Vendedor (Mánager que recibe el dinero)", "y": "Comprador (Mánager que paga)", "color": "Millones €"},
                title="Inversión Directa de Comprador ➔ Vendedor (en millones de €, 0.0 = sin interacción)",
            )
            fig_matriz.update_layout(height=480)
            st.plotly_chart(fig_matriz, use_container_width=True)

# ---------------------------------------------------------------------------
# MENÚ 6: CAPITANES Y MÉTRICAS EXTRA DEL EXCEL
# ---------------------------------------------------------------------------
with tab6:
    view_cap = df_cls[df_cls["Mánager"].isin(selected_managers)].copy()

    best_cap = view_cap.sort_values("Puntos Capitán", ascending=False).iloc[0]
    best_bonus = view_cap.sort_values("Bonus Neto Cap.", ascending=False).iloc[0]
    best_aporte = view_cap.sort_values("% Aporte Cap.", ascending=False).iloc[0]
    best_eff_ga = view_cap.sort_values("Pts / (G+A)", ascending=False).iloc[0]

    ck1, ck2, ck3, ck4 = st.columns(4)
    ck1.metric("Rey del Brazalete", best_cap["Mánager"], f"{int(best_cap['Puntos Capitán'])} pts capitán")
    ck2.metric("Mayor Bonus Neto Cap.", best_bonus["Mánager"], f"+{int(best_bonus['Bonus Neto Cap.'])} pts extra")
    ck3.metric("Mayor % Aporte Capitán", best_aporte["Mánager"], f"{best_aporte['% Aporte Cap.']}% de sus pts")
    ck4.metric("Mayor Pts / (G+A)", best_eff_ga["Mánager"], f"{best_eff_ga['Pts / (G+A)']} pts por G+A")

    st.subheader("©️ Rendimiento de Capitanes y Multiplicadores (Hoja Capitanes)")
    cols_capitanes = [
        "Posición",
        "Mánager",
        "Puntos Capitán",
        "Base Capitán",
        "Bonus Neto Cap.",
        "% Aporte Cap.",
        "Efectividad Cap. (Pts/J)",
        "Mult. Promedio",
        "Veces x3",
        "Veces x2",
        "Veces x1,5",
        "Capitanes Top (≥5 base)",
        "Puntos Sin Cap.",
    ]
    st.dataframe(
        view_cap.sort_values("Puntos Capitán", ascending=False)[cols_capitanes],
        use_container_width=True,
        hide_index=True,
    )

    cap_c1, cap_c2 = st.columns(2)
    with cap_c1:
        fig_cap_stack = px.bar(
            view_cap.sort_values("Puntos Totales", ascending=False),
            x="Mánager",
            y=["Puntos Sin Cap.", "Bonus Neto Cap."],
            barmode="stack",
            text_auto=True,
            title="Descomposición de Puntos: Base sin Capitán + Bonus Neto Capitán",
            labels={"value": "Puntos", "variable": "Componente"},
        )
        fig_cap_stack.update_layout(height=400, xaxis_tickangle=-25)
        st.plotly_chart(fig_cap_stack, use_container_width=True)

    with cap_c2:
        fig_mult = px.bar(
            view_cap.sort_values("Mult. Promedio", ascending=False),
            x="Mánager",
            y=["Veces x3", "Veces x2", "Veces x1,5"],
            barmode="stack",
            text_auto=True,
            title="Frecuencia de Multiplicadores Obtenidos (x3 / x2 / x1,5)",
            labels={"value": "Jornadas", "variable": "Multiplicador"},
            color_discrete_map={"Veces x3": "#0F766E", "Veces x2": "#3B82F6", "Veces x1,5": "#F59E0B"},
        )
        fig_mult.update_layout(height=400, xaxis_tickangle=-25)
        st.plotly_chart(fig_mult, use_container_width=True)

    cap_h1, cap_h2 = st.columns(2)
    with cap_h1:
        sub_cap = df_cap_j.loc[selected_managers, selected_rounds]
        fig_heat_cap = px.imshow(
            sub_cap,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="Tealgrn",
            title="Puntos Totales del Capitán por Jornada (Base × Multiplicador)",
        )
        fig_heat_cap.update_layout(height=360)
        st.plotly_chart(fig_heat_cap, use_container_width=True)

    with cap_h2:
        sub_mult = df_cap_mult_j.loc[selected_managers, selected_rounds]
        fig_heat_mult = px.imshow(
            sub_mult,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="Oranges",
            title="Multiplicador de Capitán por Jornada (x3 / x2 / x1,5)",
        )
        fig_heat_mult.update_layout(height=360)
        st.plotly_chart(fig_heat_mult, use_container_width=True)

    st.divider()
    st.subheader("📐 Métricas Competitivas Avanzadas (Hoja Métricas y Proyección)")
    cols_metricas_extra = [
        "Posición",
        "Mánager",
        "Puntos Totales",
        "Promedio / Jornada",
        "Mediana / J",
        "DE",
        "CV",
        "Mínima",
        "Máxima",
        "G+A",
        "Pts / (G+A)",
        "Pos. Media",
        "Victorias J",
        "Top 3 J",
    ]
    st.dataframe(view_cap[cols_metricas_extra], use_container_width=True, hide_index=True)

    ext_c1, ext_c2 = st.columns(2)
    with ext_c1:
        fig_podios = px.bar(
            view_cap.sort_values(["Victorias J", "Top 3 J"], ascending=False),
            x="Mánager",
            y=["Victorias J", "Top 3 J"],
            barmode="group",
            text_auto=True,
            title="Victorias de Jornada (1.º) y Presencias en Top 3",
            labels={"value": "Jornadas", "variable": "Logro"},
        )
        fig_podios.update_layout(height=380, xaxis_tickangle=-25)
        st.plotly_chart(fig_podios, use_container_width=True)

    with ext_c2:
        sub_rank = df_rank_j.loc[selected_managers, selected_rounds]
        fig_heat_rank = px.imshow(
            sub_rank,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="RdYlGn_r",
            title="Puesto en Cada Jornada (1 = Mejor puntuación, 10 = Peor)",
        )
        fig_heat_rank.update_layout(height=380)
        st.plotly_chart(fig_heat_rank, use_container_width=True)
