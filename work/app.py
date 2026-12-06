from pathlib import Path
import re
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

# Equivalencia entre nombres del Excel de jornadas y nombres de usuario en el muro
MANAGER_ALIASES = {
    "alejandrete": ["alejandretee.16z", "alejandrete"],
    "bep": ["bep mascaró", "bep mascaro", "bep"],
    "david": ["daavid0324", "david"],
    "donqui": ["donqui"],
    "fanaka": ["fanaka"],
    "jmsaenzrueda": ["jmsaenzrueda"],
    "juanjo": ["juanjo"],
    "kikeslot": ["kikeslot"],
    "xdecano": ["xdecano89", "xdecano"],
    "xoseliki": ["xoseliki"],
}


def canonical_manager(name: str) -> str:
    clean = str(name).strip().lower()
    for canon, aliases in MANAGER_ALIASES.items():
        if clean in aliases or any(clean.startswith(a) or a.startswith(clean) for a in aliases if len(clean) >= 3):
            return canon
    return clean


def find_file_in_repo(filename: str, fallback_keywords: list[str] | None = None) -> Path | None:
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
    val = int(round(float(valor)))
    signo = "-" if val < 0 else ""
    return f"{signo}{abs(val):,}".replace(",", ".") + " €"


@st.cache_data(ttl=60)
def load_league_data(source):
    xls = pd.ExcelFile(source)
    df_orig = pd.read_excel(xls, sheet_name="Datos Originales", header=None)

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
        last5 = np.mean(played_pts[-5:]) if n_j >= 5 else avg
        trend3 = last3 - avg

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
                "Media / J": round(avg, 1),
                "Mediana / J": round(med, 1),
                "DE": round(sd, 1),
                "CV": round(cv, 2),
                "Últ. 3J": round(last3, 1),
                "Últ. 5J": round(last5, 1),
                "Tendencia 3J": round(trend3, 1),
                "Bonus Cap.": int(net_bonus),
                "Sin Cap.": int(no_cap),
                "Goles": int(sum(goals)),
                "Asistencias": int(sum(assists)),
                "G+A": ga_tot,
                "PaC": int(sum(pac)),
                "Pos. Media": round(np.mean(ranks), 1) if ranks else 0.0,
                "Top 3 J": sum(1 for r in ranks if r <= 3),
                "Proy. Media J17": int(round(tot + avg * rem_j)),
                "Proy. Forma J17": int(round(tot + last3 * rem_j)),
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

    # Lectura de la hoja 'Resumen' (evolución y dato curioso por mánager)
    manager_profiles = {}
    if "Resumen" in xls.sheet_names:
        df_res_sheet = pd.read_excel(xls, sheet_name="Resumen", header=None)
        current_canon = None
        for _, r in df_res_sheet.iterrows():
            txt = str(r.iloc[0]).strip() if pd.notna(r.iloc[0]) else ""
            if not txt:
                continue
            header_match = re.match(r"^\d+\.\s*([^\(\n]+)", txt)
            if header_match:
                raw_m = header_match.group(1).strip()
                current_canon = canonical_manager(raw_m)
                manager_profiles[current_canon] = {"titulo": txt, "evolucion": "", "curioso": ""}
            elif current_canon and txt.lower().startswith("evolución:"):
                manager_profiles[current_canon]["evolucion"] = txt.split(":", 1)[1].strip()
            elif current_canon and txt.lower().startswith("estadística curiosa:"):
                manager_profiles[current_canon]["curioso"] = txt.split(":", 1)[1].strip()

    return df_cls, df_pts_j, df_cap_j, df_ga_j, df_pac_j, manager_profiles


@st.cache_data(ttl=60)
def load_market_data(source):
    xls = pd.ExcelFile(source)
    sheets = xls.sheet_names

    df_resumen = pd.read_excel(xls, sheet_name="Resumen_Managers") if "Resumen_Managers" in sheets else pd.DataFrame()
    df_gasto_dest = pd.read_excel(xls, sheet_name="Gasto_Hacia_Destino") if "Gasto_Hacia_Destino" in sheets else pd.DataFrame()

    if not df_gasto_dest.empty and "comprador" in df_gasto_dest.columns:
        df_gasto_dest = df_gasto_dest.set_index("comprador")

    return df_resumen, df_gasto_dest


st.title("⚽ Donqui League — Centro Analítico")
st.caption("Actualizado automáticamente desde los archivos Excel
