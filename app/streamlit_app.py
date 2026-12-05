"""
Prototype de démonstration — détection d'anomalies sur métriques serveurs.

Lancer depuis la racine du projet :
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anomaly.data import Series, list_series, load_series  # noqa: E402
from anomaly.detectors import MedianEnsemble, all_detectors  # noqa: E402
from anomaly.evaluation import classify_false_positives, evaluate, to_alarms  # noqa: E402
from anomaly.plots import METHOD_COLORS  # noqa: E402

RESULTS = ROOT / "results"

st.set_page_config(page_title="Détection d'anomalies — supervision IT", page_icon="📈", layout="wide")


# --------------------------------------------------------------------------
# Chargements (mis en cache)
# --------------------------------------------------------------------------

@st.cache_data
def get_series_names() -> list[str]:
    return list_series()


@st.cache_data
def get_series(name: str) -> Series:
    return load_series(name)


@st.cache_data
def get_calibrated() -> dict:
    path = RESULTS / "thresholds.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["thresholds"]
    return {}


def build_detector(method: str, params: dict, calibrated: dict):
    det = all_detectors()[method]
    if params:
        det = replace(det, **params)
    if isinstance(det, MedianEnsemble):
        # les membres utilisent leurs seuils calibrés (sinon le vote n'a pas de sens)
        det.members = [replace(m, threshold=calibrated.get(m.name, m.threshold)) for m in det.members]
    return det


@st.cache_data(show_spinner="Calcul des scores…")
def compute_scores(series_key: str, values: np.ndarray, train_end: int, method: str,
                   params_items: tuple, calibrated_items: tuple) -> np.ndarray:
    det = build_detector(method, dict(params_items), dict(calibrated_items))
    return det.score(values, train_end)


# --------------------------------------------------------------------------
# Barre latérale
# --------------------------------------------------------------------------

st.sidebar.title("Paramètres")

source = st.sidebar.radio("Données", ["Séries NAB (AWS CloudWatch)", "Importer un CSV"])

series: Series | None = None
if source.startswith("Séries"):
    try:
        names = get_series_names()
    except FileNotFoundError:
        st.error("Données absentes. Lancer d'abord `python scripts/download_nab.py`.")
        st.stop()
    default = names.index("rds_cpu_utilization_e47b3b") if "rds_cpu_utilization_e47b3b" in names else 0
    name = st.sidebar.selectbox("Série", names, index=default)
    series = get_series(name)
else:
    up = st.sidebar.file_uploader("CSV avec colonnes timestamp, value", type="csv")
    if up is None:
        st.info("Importer un fichier CSV (colonnes `timestamp` et `value`, pas régulier conseillé).")
        st.stop()
    df = pd.read_csv(up, parse_dates=["timestamp"]).set_index("timestamp").sort_index()
    series = Series(name=up.name, df=df[["value"]].astype(float))

calibrated = get_calibrated()
methods = list(all_detectors().keys())
method = st.sidebar.selectbox("Méthode", methods, index=0)
det_default = all_detectors()[method]

params = {}
with st.sidebar.expander("Hyperparamètres"):
    if hasattr(det_default, "window") and method in ("Z-score glissant", "IQR glissant"):
        hours = st.slider("Fenêtre glissante (heures)", 1, 48, det_default.window // 12)
        params["window"] = hours * 12
    if method == "LOF":
        params["n_neighbors"] = st.slider("Nombre de voisins k", 5, 100, det_default.n_neighbors)
    if method == "Isolation Forest":
        params["n_estimators"] = st.slider("Nombre d'arbres", 50, 400, det_default.n_estimators, step=50)
    if method == "Isolation Forest réentraîné":
        days = st.slider("Réentraînement tous les … jours", 1, 4, 1)
        params["refit_every"] = days * 288
    if method == "Autoencodeur":
        hours = st.slider("Taille de la fenêtre d'entrée (heures)", 1, 6, det_default.window // 12)
        params["window"] = hours * 12
    if not params:
        st.caption("Pas d'hyperparamètre réglable ici pour cette méthode.")

mode = st.sidebar.radio(
    "Seuil",
    ["Calibré (1 alarme/jour)", "Manuel"],
    help="Le seuil calibré est celui qui donne en moyenne 1 alarme par jour et par série "
         "sur l'ensemble du benchmark (calcul sans les labels, voir le README).",
)
default_th = float(calibrated.get(method, det_default.threshold))
if mode == "Manuel":
    threshold = st.sidebar.number_input("Seuil sur le score", value=round(default_th, 2), step=0.1, format="%.2f")
else:
    threshold = default_th
    st.sidebar.caption(f"Seuil utilisé : **{threshold:.2f}**")

merge_min = st.sidebar.slider("Regrouper les détections espacées de moins de (min)", 5, 120, 30, step=5)

# --------------------------------------------------------------------------
# Calcul
# --------------------------------------------------------------------------

x = series.values
train_end = series.probation_end
scores = compute_scores(series.name, x, train_end, method,
                        tuple(sorted(params.items())), tuple(sorted(calibrated.items())))
flags = scores > threshold
flags[:train_end] = False
alarms = to_alarms(flags, merge_gap=merge_min // 5)
has_labels = bool(series.windows)

# --------------------------------------------------------------------------
# Affichage
# --------------------------------------------------------------------------

st.title("Détection d'anomalies sur des métriques serveurs")
st.caption(f"**{series.name}** — {series.description or 'série importée'} · "
           f"{len(x)} points · du {series.df.index[0]:%d/%m/%Y} au {series.df.index[-1]:%d/%m/%Y} · "
           f"méthode : **{method}** ({getattr(det_default, 'family', '')})")

tab_detect, tab_compare, tab_global, tab_about = st.tabs(
    ["🔎 Détection", "⚖️ Comparer les méthodes", "📊 Résultats globaux", "ℹ️ À propos"])

with tab_detect:
    if has_labels:
        res = evaluate(series, flags)
        c = st.columns(6)
        c[0].metric("Détectées", f"{res['windows_detected']}/{res['n_windows']}")
        c[1].metric("Alarmes", res["n_alarms"])
        c[2].metric("Précision", f"{res['precision_ev']:.0%}")
        c[3].metric("Rappel", "—" if np.isnan(res["recall_ev"]) else f"{res['recall_ev']:.0%}")
        c[4].metric("Fausses alarmes/j", f"{res['fp_per_day']:.2f}")
        delay = res["median_delay_min"]
        c[5].metric("Délai médian", "—" if np.isnan(delay) else f"{delay:+.0f} min",
                    help="Instant de la 1re détection moins instant labellisé. Négatif = détecté avant.")
    else:
        st.metric("Alarmes levées", len(alarms))

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.68, 0.32],
                        vertical_spacing=0.06)
    idx = series.df.index

    fig.add_trace(go.Scatter(x=idx, y=x, mode="lines", name="Valeur",
                             line=dict(color="#191919", width=1)), row=1, col=1)
    det_idx = np.flatnonzero(flags)
    fig.add_trace(go.Scatter(x=idx[det_idx], y=x[det_idx], mode="markers", name="Détection",
                             marker=dict(color="#dc3c3d", size=6)), row=1, col=1)
    fig.add_trace(go.Scatter(x=idx, y=scores, mode="lines", name="Score",
                             line=dict(color=METHOD_COLORS.get(method, "#257de0"), width=1)), row=2, col=1)
    # les zones sont ajoutées APRÈS les courbes : plotly ignore les formes
    # posées sur un sous-graphique encore vide
    fig.add_vrect(x0=idx[0], x1=idx[train_end], fillcolor="#bbbbbb", opacity=0.2,
                  line_width=0, layer="below")
    for a, b in series.windows:
        fig.add_vrect(x0=a, x1=b, fillcolor="#dc3c3d", opacity=0.12, line_width=0, layer="below")
    for p in series.anomaly_points:
        fig.add_vline(x=p, line_dash="dot", line_color="#dc3c3d", line_width=1)
    fig.add_hline(y=threshold, line_dash="dash", line_color="#666666", row=2, col=1,
                  annotation_text=f"seuil = {threshold:.2f}", annotation_position="top left")
    fig.update_layout(height=560, margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified",
                      legend=dict(orientation="h", y=1.08), template="simple_white")
    fig.update_yaxes(title_text="valeur", row=1, col=1)
    # on coupe l'axe du score : un seul pic énorme écraserait tout le reste
    ymax = max(2.5 * threshold, float(np.nanpercentile(scores[train_end:], 99.5)))
    fig.update_yaxes(title_text="score", row=2, col=1,
                     range=[min(0.0, float(np.nanmin(scores))), ymax])
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Zones rouges = fenêtres d'anomalie labellisées par le NAB, pointillés = instant exact. "
               "Zone grise = période d'apprentissage (15 % de la série), non évaluée.")

    if alarms:
        st.subheader("Liste des alarmes")
        rows = []
        wins = res["_windows"] if has_labels else []
        fp_cats = {}
        if has_labels:
            fp = classify_false_positives(series, res)
            fp_cats = dict(zip(fp["start"], fp["category"]))
        for al in alarms:
            ok = any(al.start <= b and al.end >= a for a, b in wins)
            rows.append({
                "début": idx[al.start],
                "durée (min)": al.length * 5,
                "score max": float(scores[al.start:al.end + 1].max()),
                "verdict": ("✅ vraie anomalie" if ok else f"❌ fausse alarme ({fp_cats.get(idx[al.start], '?')})")
                if has_labels else "—",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        st.caption("Avec le regroupement choisi, la liste peut différer légèrement du décompte "
                   "officiel (qui regroupe toujours à 30 min).")

with tab_compare:
    st.write("Toutes les méthodes sur cette série, chacune à son seuil calibré.")
    if st.button("Lancer la comparaison"):
        rows = []
        prog = st.progress(0.0)
        for i, m in enumerate(methods):
            sc = compute_scores(series.name, x, train_end, m, (), tuple(sorted(calibrated.items())))
            th = float(calibrated.get(m, all_detectors()[m].threshold))
            fl = sc > th
            fl[:train_end] = False
            if has_labels:
                r = evaluate(series, fl)
                rows.append({"méthode": m, "détectées": f"{r['windows_detected']}/{r['n_windows']}",
                             "alarmes": r["n_alarms"], "précision": r["precision_ev"],
                             "rappel": r["recall_ev"], "F1": r["f1_ev"],
                             "FP/jour": r["fp_per_day"]})
            else:
                rows.append({"méthode": m, "alarmes": len(to_alarms(fl))})
            prog.progress((i + 1) / len(methods))
        st.dataframe(pd.DataFrame(rows).style.format(precision=2), use_container_width=True, hide_index=True)

with tab_global:
    path = RESULTS / "benchmark_budget.csv"
    if not path.exists():
        st.warning("Lancer `python scripts/run_benchmark.py` pour générer les résultats globaux.")
    else:
        st.subheader("Benchmark sur les 17 séries — budget de 1 alarme/jour/série")
        df = pd.read_csv(path)
        show = df[["method", "precision_ev", "recall_ev", "f1_ev", "windows_detected",
                   "n_alarms", "fp_per_day", "median_delay_min", "time_s"]].rename(columns={
            "method": "méthode", "precision_ev": "précision", "recall_ev": "rappel", "f1_ev": "F1",
            "windows_detected": "anomalies détectées", "n_alarms": "alarmes",
            "fp_per_day": "FP/jour/série", "median_delay_min": "délai médian (min)",
            "time_s": "temps total (s)"})
        show["anomalies détectées"] = show["anomalies détectées"].fillna("—")
        st.dataframe(show.style.format(precision=3, na_rep="—")
                     .format("{:.0f}", subset=["alarmes"], na_rep="—"),
                     use_container_width=True, hide_index=True)
        st.caption("Hasard = alarmes tirées au hasard, même nombre que les méthodes "
                   "(moyenne sur 50 tirages). C'est le plancher à battre.")
        figs = sorted((RESULTS / "figures").glob("*.png"))
        cols = st.columns(2)
        for i, f in enumerate(figs[1:6]):
            cols[i % 2].image(str(f), use_container_width=True)

with tab_about:
    st.markdown((ROOT / "app" / "about.md").read_text(encoding="utf-8"))
