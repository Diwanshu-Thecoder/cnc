from __future__ import annotations

from datetime import date
from html import escape
from io import BytesIO
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app import DSS, export_xlsx

ROOT = Path(__file__).resolve().parent
PAGES = ["Estimate", "Record a run", "Compare runs", "Algorithm results", "Validation & evidence", "Research methodology", "About"]

# One colour per component, reused for the result card, chart and model cards
# so the operator can tell at a glance which drive they are looking at.
COMPONENTS = {
    "X-axis": {"label": "X-axis feed drive", "color": "#0A66A8"},
    "Z-axis": {"label": "Z-axis feed drive", "color": "#00857A"},
    "Spindle": {"label": "Spindle motor", "color": "#C2570C"},
}
FIELD_LABELS = {
    "Elapsed_Time_s": "Elapsed time (s)",
    "Nominal_Time_s": "Nominal time setting (s)",
    "Speed_RPM": "Speed setting (rpm)",
    "Feed_Rate": "Feed setting (as recorded)",
}
FINAL_VALIDATION = [
    {"Component": "X-axis", "Model": "Time-only Linear", "Endpoint R²": 0.990960,
     "Endpoint RMSE (Wh)": 0.639636, "Endpoint MAE (Wh)": 0.537792,
     "Time-only baseline RMSE (Wh)": 0.639636, "RMSE reduction (%)": 0.000},
    {"Component": "Z-axis", "Model": "Ridge", "Endpoint R²": 0.984782,
     "Endpoint RMSE (Wh)": 0.921924, "Endpoint MAE (Wh)": 0.796939,
     "Time-only baseline RMSE (Wh)": 1.833203, "RMSE reduction (%)": 49.710},
    {"Component": "Spindle", "Model": "K-Nearest Neighbors", "Endpoint R²": 0.901293,
     "Endpoint RMSE (Wh)": 2.266018, "Endpoint MAE (Wh)": 1.648182,
     "Time-only baseline RMSE (Wh)": 5.882033, "RMSE reduction (%)": 61.476},
]
CONTEXT_KEYS = ("material", "tool", "workpiece", "coolant", "machine_state", "boundary", "meter", "calibration_date")

st.set_page_config(page_title="CNC Energy Decision Support", page_icon="⚙️", layout="wide",
                   initial_sidebar_state="collapsed")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Semi+Condensed:wght@500;600;700&display=swap');
    :root {--ink:#1B2328; --muted:#56646d; --line:#D5DCE0; --card:#ffffff; --accent:#0A66A8;
           --ok:#1E7A4D; --warn:#B86E00; --bad:#B3261E;}
    .stApp, .stApp p, .stApp label, .stApp li, .stApp input, .stApp textarea, .stApp button,
    .stApp [data-testid="stMetricLabel"], .stApp [data-testid="stCaptionContainer"] {font-family:'Barlow',system-ui,sans-serif;}
    h1, h2, h3, h4, [data-testid="stMetricValue"], .dss-display {font-family:'Barlow Semi Condensed','Barlow',system-ui,sans-serif !important;
        letter-spacing:-.01em; color:var(--ink); font-variant-numeric:tabular-nums;}
    .block-container {max-width:1360px; padding-top:1rem; padding-bottom:3rem;}
    [data-testid="stHeader"] {background:transparent;}
    p, label, .stCaption, [data-testid="stCaptionContainer"] {color:var(--muted);}
    h2 {font-size:1.7rem !important; margin-bottom:.1rem !important;}
    h4 {font-size:1.1rem !important;}

    /* Header */
    .dss-top {display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; flex-wrap:wrap; margin-bottom:.6rem;}
    .dss-title {font-family:'Barlow Semi Condensed',sans-serif; font-size:1.85rem; font-weight:700; color:var(--ink); line-height:1.1;}
    .dss-sub {color:var(--muted); font-size:.95rem; margin-top:.2rem;}
    .dss-tag {display:inline-block; color:var(--warn); background:#FFF4E0; border:1px solid #F0D5A2;
        padding:.2rem .6rem; border-radius:6px; font-size:.82rem; font-weight:600;}

    /* Radios: pills by default, underlined tabs for the main navigation */
    div[role="radiogroup"] {gap:.4rem; flex-wrap:wrap;}
    div[role="radiogroup"] label {background:var(--card); border:1px solid var(--line); border-radius:8px;
        padding:.35rem .85rem; margin:0; cursor:pointer;}
    div[role="radiogroup"] label > div:first-child {display:none;}
    div[role="radiogroup"] label p {color:var(--ink); font-weight:500; margin:0;}
    div[role="radiogroup"] label:hover {border-color:#9fb0ba;}
    div[role="radiogroup"] label:has(input:checked) {background:var(--ink); border-color:var(--ink);}
    div[role="radiogroup"] label:has(input:checked) p {color:#fff;}
    div[role="radiogroup"] label:has(input:focus-visible) {outline:2px solid var(--accent); outline-offset:2px;}
    .st-key-page_nav div[role="radiogroup"] {gap:0; border-bottom:1px solid var(--line); flex-wrap:nowrap; overflow-x:auto;}
    .st-key-page_nav div[role="radiogroup"] label {background:transparent; border:0; border-radius:0;
        border-bottom:3px solid transparent; padding:.65rem 1.1rem; white-space:nowrap;}
    .st-key-page_nav div[role="radiogroup"] label p {font-size:1.02rem; color:var(--muted);}
    .st-key-page_nav div[role="radiogroup"] label:has(input:checked) {background:transparent; border-bottom-color:var(--accent);}
    .st-key-page_nav div[role="radiogroup"] label:has(input:checked) p {color:var(--accent); font-weight:600;}

    /* Controls */
    .stButton button, .stDownloadButton button {border-radius:8px; font-weight:600; min-height:2.7rem;}
    input, textarea, [data-baseweb="select"] > div {border-radius:8px !important;}
    [data-testid="stVerticalBlockBorderWrapper"] {border-color:var(--line); border-radius:12px; background:var(--card);}
    [data-testid="stMetric"] {background:var(--card); border:1px solid var(--line); border-radius:10px; padding:.75rem 1rem;}
    [data-testid="stDataFrame"] {border:1px solid var(--line); border-radius:10px; overflow:hidden;}

    /* Estimate result */
    .dss-result {border-left:6px solid var(--accent); background:#F7F9FA; border-radius:8px; padding:.9rem 1.1rem; margin:.2rem 0 .8rem;}
    .dss-result-label {color:var(--muted); font-size:.92rem; font-weight:500;}
    .dss-result-number {font-family:'Barlow Semi Condensed',sans-serif; font-size:3.4rem; line-height:1; font-weight:700; color:var(--accent);
        font-variant-numeric:tabular-nums;}
    .dss-result-unit {font-size:1.15rem; color:var(--muted); font-weight:600; margin-left:.4rem;}
    .dss-result-meta {color:var(--muted); font-size:.92rem; margin-top:.4rem;}
    .dss-note {border-left:3px solid var(--warn); background:#FFF8EB; padding:.5rem .8rem; border-radius:0 8px 8px 0;
        color:#5e4a22; font-size:.9rem; margin:.4rem 0 .8rem;}
    .dss-info {border-left:3px solid var(--accent); background:#EAF3FA; padding:.5rem .8rem; border-radius:0 8px 8px 0;
        color:#254a66; font-size:.9rem; margin:.4rem 0;}

    /* Preferred run */
    .dss-winner {border:1px solid var(--line); border-left:6px solid var(--ok); background:var(--card); border-radius:10px;
        padding:1rem 1.2rem; margin:.4rem 0 1rem;}
    .dss-winner-head {display:flex; justify-content:space-between; align-items:baseline; gap:1rem; flex-wrap:wrap;}
    .dss-badge {color:var(--ok); background:#E6F4EC; border-radius:6px; padding:.15rem .55rem; font-size:.85rem; font-weight:600;}
    .dss-winner-score {color:var(--muted); font-size:.95rem;}
    .dss-winner-title {font-family:'Barlow Semi Condensed',sans-serif; font-size:1.7rem; font-weight:700; color:var(--ink); margin:.35rem 0 .1rem;}
    .dss-chips {display:flex; gap:.4rem; flex-wrap:wrap; margin:.3rem 0 .2rem;}
    .dss-chip {background:#EEF1F3; border-radius:6px; padding:.12rem .55rem; font-size:.88rem; color:var(--ink);}
    .dss-stats {display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:.8rem; margin-top:.8rem;}
    .dss-stat-value {font-family:'Barlow Semi Condensed',sans-serif; font-size:1.65rem; font-weight:700; color:var(--ink); font-variant-numeric:tabular-nums;}
    .dss-stat-label {color:var(--muted); font-size:.88rem;}

    /* Checklist */
    .dss-check {display:flex; gap:.5rem; align-items:flex-start; padding:.22rem 0; font-size:.93rem; color:var(--ink);}
    .dss-check-ok {color:var(--ok); font-weight:700;}
    .dss-check-todo {color:var(--warn); font-weight:700;}
    .dss-empty {border:1.5px dashed #B5C1C8; border-radius:10px; padding:1.2rem; background:#F7F9FA; color:var(--muted);}
    .dss-method-wrap {width:100%; overflow-x:auto; background:#F7F9FA; border:1px solid var(--line); border-radius:12px; padding:.6rem;}
    .dss-method-svg {display:block; width:100%; min-width:800px; height:auto;}
    .dss-method-note {border-left:4px solid var(--warn); background:#FFF8EB; border-radius:0 9px 9px 0;
        padding:.8rem 1rem; color:#5e4a22; margin:.8rem 0;}
    @media (max-width: 640px) {.dss-result-number {font-size:2.6rem;} .dss-title {font-size:1.5rem;}}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def load_dss() -> DSS:
    model_dir = ROOT / "models"
    if not (model_dir / "manifest.json").is_file():
        model_dir = ROOT
    return DSS(model_dir)


try:
    dss = load_dss()
except Exception as exc:
    st.error(f"The research models could not be loaded: {exc}")
    st.stop()

for key, default in (("latest", None), ("scenarios", []), ("record_form_version", 0), ("page_nav", PAGES[0])):
    if key not in st.session_state:
        st.session_state[key] = default

metadata = dss.metadata()
model_details = dss.models


# ───────────────────────── helpers (comparison logic unchanged) ─────────────────────────
def comp_label(component: str) -> str:
    return COMPONENTS.get(component, {}).get("label", component)


def comp_color(component: str) -> str:
    return COMPONENTS.get(component, {}).get("color", "#0A66A8")


def navigate_to(page: str) -> None:
    st.session_state.page_nav = page


def valid_calibration_date(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def eligibility_reasons(run: dict) -> list[str]:
    outcome = run.get("outcome", {})
    context = run.get("context", {})
    elapsed = run["inputs"].get("Elapsed_Time_s", 0)
    accepted = outcome.get("accepted_parts", 0)
    total = outcome.get("total_parts", 0)
    reasons = []
    if accepted <= 0:
        reasons.append("Enter at least one accepted part")
    if total < accepted:
        reasons.append("Accepted parts exceed total parts")
    if not outcome.get("quality_rule"):
        reasons.append("Enter the quality rule")
    if outcome.get("quality_status") != "pass":
        reasons.append("Set the quality result to Pass")
    required_rate = outcome.get("required_rate", 0)
    if required_rate <= 0:
        reasons.append("Enter a required output above zero")
    if (outcome.get("boundary_energy_Wh") or 0) <= 0:
        reasons.append("Enter measured energy")
    if elapsed <= 0:
        reasons.append("Elapsed time must be above zero")
    elif accepted > 0 and required_rate > 0 and accepted * 3600 / elapsed < required_rate:
        reasons.append("Measured output is below the required rate")
    context_labels = {
        "material": "material / grade", "tool": "tool ID / condition", "workpiece": "workpiece / part",
        "coolant": "coolant state", "machine_state": "machine state", "boundary": "measurement boundary",
        "meter": "meter / sensor ID", "calibration_date": "calibration date", "run_id": "run ID",
    }
    missing = [label for key, label in context_labels.items() if not context.get(key)]
    if missing:
        reasons.append("Complete traceability: " + ", ".join(missing))
    return reasons


def qualifies(run: dict) -> bool:
    return not eligibility_reasons(run)


def same_context(group: list[dict]) -> bool:
    criteria = ("quality_rule", "required_rate")
    if any(len({run.get("outcome", {}).get(key) for run in group}) != 1 for key in criteria):
        return False
    return all(
        len({str(run.get("context", {}).get(key, "")).strip().lower() for run in group}) == 1
        for key in CONTEXT_KEYS
    )


def matched_groups(scenarios: list[dict]) -> list[list[dict]]:
    grouped: dict[tuple, list[dict]] = {}
    for run in scenarios:
        outcome = run.get("outcome", {})
        key = (run["component"], run["inputs"].get("Elapsed_Time_s"),
               outcome.get("required_rate"), outcome.get("quality_rule"))
        grouped.setdefault(key, []).append(run)
    groups = [g for g in grouped.values() if len(g) >= 2 and same_context(g) and all(qualifies(r) for r in g)]
    for group in groups:
        group.sort(key=lambda r: r["outcome"]["boundary_energy_Wh"] / r["outcome"]["accepted_parts"])
    return groups


def checklist(items: list[tuple[bool, str]]) -> None:
    rows = "".join(
        f'<div class="dss-check"><span class="{"dss-check-ok" if ok else "dss-check-todo"}">{"✓" if ok else "○"}</span>'
        f'<span>{escape(text)}</span></div>' for ok, text in items
    )
    st.markdown(rows, unsafe_allow_html=True)


def seed_record_form(version: int) -> None:
    """Pre-fill a fresh record form: next run ID, plus context carried over from the last saved run."""
    if f"run_id_{version}" in st.session_state:
        return
    scenarios = st.session_state.scenarios
    st.session_state[f"run_id_{version}"] = f"Run {len(scenarios) + 1}"
    if scenarios:
        last = scenarios[-1]
        for key in CONTEXT_KEYS:
            st.session_state[f"{key}_{version}"] = last.get("context", {}).get(key, "")
        st.session_state[f"quality_rule_{version}"] = last.get("outcome", {}).get("quality_rule", "")
        st.session_state[f"required_rate_{version}"] = float(last.get("outcome", {}).get("required_rate", 0.0))


def energy_chart(result: dict) -> alt.Chart:
    color = comp_color(result["component"])
    df = pd.DataFrame(result["curve"], columns=["t", "e"])
    x = alt.X("t:Q", title="Elapsed time (s)")
    y = alt.Y("e:Q", title="Cumulative energy (Wh)", scale=alt.Scale(zero=True))
    tip = [alt.Tooltip("t:Q", title="Time (s)", format=".1f"), alt.Tooltip("e:Q", title="Energy (Wh)", format=".3f")]
    base = alt.Chart(df).encode(x=x, y=y, tooltip=tip)
    end = alt.Chart(df.tail(1)).mark_point(filled=True, size=110, color=color, opacity=1).encode(x="t:Q", y="e:Q", tooltip=tip)
    return (base.mark_area(opacity=.12, color=color) + base.mark_line(color=color, strokeWidth=2.6) + end).properties(height=270)


# ───────────────────────── header and navigation ─────────────────────────
scenarios = st.session_state.scenarios
all_groups = matched_groups(scenarios)

st.markdown(
    '<div class="dss-top"><div><div class="dss-title">CNC Energy Decision Support</div>'
    '<div class="dss-sub">Estimate component energy, record measured runs, and compare them fairly.</div></div>'
    '<div><span class="dss-tag">Research prototype · manual data · no machine connection</span></div></div>',
    unsafe_allow_html=True,
)


def nav_label(page: str) -> str:
    n = len(scenarios)
    if page == "Estimate":
        return "1  Estimate"
    if page == "Record a run":
        return "2  Record a run" + (f"  ({n} saved)" if n else "")
    if page == "Compare runs":
        return "3  Compare runs" + (f"  ({len(all_groups)} matched)" if all_groups else "")
    if page == "Algorithm results":
        return "4  Algorithm results"
    if page == "Validation & evidence":
        return "5  Validation & evidence"
    if page == "Research methodology":
        return "6  Research methodology"
    return "7  About"


page = st.radio("Workflow", PAGES, horizontal=True, label_visibility="collapsed",
                key="page_nav", format_func=nav_label)
st.write("")

# ───────────────────────── 1 · Estimate ─────────────────────────
if page == "Estimate":
    st.header("Estimate energy for a scenario")
    st.caption("Pick a component and enter settings. The estimate updates as you change them.")

    entry, result_panel = st.columns([0.9, 1.1], gap="large")
    with entry.container(border=True):
        component = st.radio("Component", list(metadata.keys()), format_func=comp_label,
                             horizontal=True, key="component")
        model_info = metadata[component]
        st.caption(f"Model: {model_info['model']}")

        model_fields = list(model_info["features"])
        context_fields = [f for f in model_info["bounds"] if f not in model_fields]
        values: dict[str, float] = {}

        def field_input(field: str, container, is_model_input: bool) -> None:
            low, high = model_info["bounds"][field]
            default = min(max(20.0, low), high) if field == "Elapsed_Time_s" else low
            with container:
                values[field] = st.number_input(
                    FIELD_LABELS.get(field, field), min_value=float(low), max_value=float(high),
                    value=float(default if is_model_input else low),
                    step=0.1 if field == "Feed_Rate" else 1.0, key=f"input_{component}_{field}",
                    help=f"Observed study range: {low:g}–{high:g}",
                )
                st.caption(f"Range {low:g}–{high:g}")

        st.markdown("#### Settings")
        cols = st.columns(2, gap="medium")
        for i, field in enumerate(model_fields):
            field_input(field, cols[i % 2], True)
        if context_fields:
            with st.expander("Other study settings (do not change this estimate)"):
                st.caption("Checked against the study limits but not used by this model.")
                cols = st.columns(2, gap="medium")
                for i, field in enumerate(context_fields):
                    field_input(field, cols[i % 2], False)
        if "Elapsed_Time_s" in model_info["bounds"] and "Nominal_Time_s" in model_info["bounds"]:
            st.caption("Elapsed time is how long the run lasts. Nominal time is a separate machine setting.")

    request = {"component": component, **values}
    error = None
    try:
        result = dss.predict(request)
        result["request"] = request
        st.session_state.latest = result
    except Exception as exc:  # out-of-range or invalid input
        st.session_state.latest = None
        error = str(exc)

    latest = st.session_state.latest
    with result_panel.container(border=True):
        if error:
            st.error(error)
        elif latest:
            color = comp_color(latest["component"])
            st.markdown(
                f'<div class="dss-result" style="border-left-color:{color}">'
                f'<div class="dss-result-label">Predicted cumulative energy · {escape(comp_label(latest["component"]))}</div>'
                f'<div><span class="dss-result-number" style="color:{color}">{latest["energy_Wh"]:.3f}</span>'
                '<span class="dss-result-unit">Wh</span></div>'
                f'<div class="dss-result-meta">{latest["energy_kWh"]:.5f} kWh over {latest["inputs"]["Elapsed_Time_s"]:g} s '
                f'· {escape(latest["model"])}</div></div>',
                unsafe_allow_html=True,
            )
            st.altair_chart(energy_chart(latest))
            support_file = ROOT / "observed_conditions.csv"
            if support_file.is_file():
                support = pd.read_csv(support_file)
                setting_fields = ["Speed_RPM"] if latest["component"] == "Spindle" else ["Nominal_Time_s", "Speed_RPM", "Feed_Rate"]
                matches = support[support["Component"] == latest["component"]]
                for field in setting_fields:
                    matches = matches[np.isclose(matches[field].astype(float), float(latest["inputs"][field]), rtol=0, atol=1e-8)]
                if matches.empty:
                    st.warning("No exact joint setting combination appears in the retained experiments. Inputs may be within individual ranges, but this scenario is untested.")
                else:
                    observed = matches.iloc[0]
                    requested = float(latest["inputs"]["Elapsed_Time_s"])
                    low_t, high_t = float(observed["Min_Elapsed_Time_s"]), float(observed["Max_Elapsed_Time_s"])
                    if requested > high_t:
                        st.warning(f"This setting combination appears in {int(observed['Retained_Runs'])} retained runs, but the requested duration exceeds the longest recorded run ({high_t:g} s). Treat it as extrapolation.")
                    elif requested > 0 and requested < low_t:
                        st.warning(f"The setting combination was observed, but the requested duration is below the recorded time range ({low_t:g}–{high_t:g} s).")
                    elif requested == 0:
                        st.info("The settings match an observed condition. Zero energy is the model's boundary anchor, not a measured sample.")
                    else:
                        st.success(f"Observed setting combination · {int(observed['Retained_Runs'])} retained runs · recorded duration {low_t:g}–{high_t:g} s.")
            else:
                st.warning("The study condition lookup is missing; joint setting coverage cannot be checked.")
            with st.expander("How to read this estimate"):
                st.write("The line shows predicted cumulative energy for this component as elapsed time increases. "
                         "It starts at zero and never decreases.")
                st.write(f"Model inputs: {', '.join(FIELD_LABELS.get(f, f) for f in latest['features'])}.")
                st.write(f"The output safeguard adjusted {latest['guard_changes']} curve points.")
                st.caption(latest["status"])
            st.button("Record a measured run for this estimate", on_click=navigate_to, args=("Record a run",),
                      type="primary", use_container_width=True)

    with st.expander("Study limits"):
        st.write(
            "This is a retrospective research model for one study machine. Its input ranges are marginal ranges; "
            "they do not establish that every combination was tested. The energy response is component-labelled "
            "and is not verified as isolated motor or whole-machine energy. No calibrated prediction intervals are available."
        )

# ───────────────────────── 2 · Record a run ─────────────────────────
elif page == "Record a run":
    st.header("Record a measured run")
    st.caption("Enter what actually happened on the machine. These values are measurements, not model predictions.")
    with st.expander("Restore runs from a previous DSS workbook"):
        st.caption("Choose a workbook previously downloaded from this DSS. Restored records are added to this browser session.")
        restore_file = st.file_uploader("DSS run log (.xlsx)", type=["xlsx"], key="restore_run_log")
        if restore_file is not None and st.button("Restore saved runs", key="restore_runs_button"):
            try:
                imported = pd.read_excel(restore_file, sheet_name="Scenario summary")
                existing = {(r.get("component"), str(r.get("context", {}).get("run_id", ""))) for r in st.session_state.scenarios}
                restored, skipped = 0, 0
                for _, row in imported.iterrows():
                    component = str(row.get("Component", ""))
                    if component not in metadata:
                        skipped += 1
                        continue
                    def cell_num(label, default=None):
                        value = row.get(label, default)
                        return default if pd.isna(value) else float(value)
                    request = {"component": component, "Elapsed_Time_s": cell_num("Elapsed (s)", 0)}
                    if component != "Spindle":
                        request.update({"Nominal_Time_s": cell_num("Nominal (s)"),
                                        "Speed_RPM": cell_num("Speed (rpm)"),
                                        "Feed_Rate": cell_num("Feed setting")})
                    else:
                        request["Speed_RPM"] = cell_num("Speed (rpm)")
                    run_id_value = row.get("Run / repetition ID", "")
                    run_id = "" if pd.isna(run_id_value) else str(run_id_value)
                    if (component, run_id) in existing:
                        skipped += 1
                        continue
                    estimate = dss.predict(request)
                    estimate["request"] = request
                    q = row.get("Quality check", "")
                    q = "" if pd.isna(q) else str(q).lower()
                    rule = row.get("Quality rule", "")
                    rule = "" if pd.isna(rule) else str(rule)
                    accepted = cell_num("Accepted parts", 0)
                    total = cell_num("Total parts", 0)
                    rate = cell_num("Required output (parts/h)", 0)
                    energy = cell_num("Actual boundary energy (Wh)")
                    estimate["outcome"] = {"accepted_parts": int(accepted or 0), "total_parts": int(total or 0),
                        "quality_rule": rule, "quality_status": q, "required_rate": rate or 0,
                        "boundary_energy_Wh": energy}
                    def cell_text(label):
                        value = row.get(label, "")
                        return "" if pd.isna(value) else str(value)
                    estimate["context"] = {"material": cell_text("Material / grade"), "tool": cell_text("Tool / wear"),
                        "workpiece": cell_text("Workpiece / part"), "coolant": cell_text("Coolant"),
                        "machine_state": cell_text("Machine state"), "boundary": cell_text("Measurement boundary"),
                        "meter": cell_text("Meter / sensor ID"), "calibration_date": cell_text("Calibration date"),
                        "run_id": run_id}
                    st.session_state.scenarios.append(estimate)
                    existing.add((component, run_id))
                    restored += 1
                st.success(f"Restored {restored} run(s). Skipped {skipped} unsupported or duplicate row(s).")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not restore this workbook: {exc}")
    latest = st.session_state.latest
    if not latest:
        st.markdown('<div class="dss-empty"><b>No estimate to link yet.</b><br>Create an estimate first. '
                    'The run record is attached to that scenario.</div>', unsafe_allow_html=True)
        st.write("")
        st.button("Go to Estimate", on_click=navigate_to, args=("Estimate",), type="primary")
    else:
        version = st.session_state.record_form_version
        seed_record_form(version)
        k = lambda name: f"{name}_{version}"  # noqa: E731
        main, side = st.columns([2, 1], gap="large")

        with main:
            with st.container(border=True):
                st.markdown("#### Production")
                a, b, c = st.columns(3)
                accepted = a.number_input("Accepted parts", min_value=0, step=1, key=k("accepted"))
                total = b.number_input("Total parts made", min_value=0, step=1, key=k("total"))
                required_rate = c.number_input(
                    "Required output (parts/h)", min_value=0.0, step=1.0, key=k("required_rate"),
                    help="Must be above zero for a constrained comparison.")
            with st.container(border=True):
                st.markdown("#### Quality")
                a, b = st.columns([2, 1])
                quality_rule = a.text_input("Quality rule checked", key=k("quality_rule"),
                                            placeholder="e.g. drawing rev C, surface finish Ra ≤ 1.6")
                quality_status = b.radio("Quality result", ["Not recorded", "Pass", "Fail"], horizontal=True, key=k("quality_status"))
            with st.container(border=True):
                st.markdown("#### Energy")
                measured_energy = st.number_input(
                    "Measured energy at the declared boundary (Wh)", min_value=0.0, step=0.1, key=k("measured_energy"),
                    help="Comparisons use this measured value, not the component model estimate.")
            with st.container(border=True):
                st.markdown("#### Traceability")
                if scenarios:
                    st.markdown('<div class="dss-info">Context is carried over from your last saved run. '
                                'Change anything that differed. Runs only compare when these descriptions match.</div>',
                                unsafe_allow_html=True)
                else:
                    st.caption("Use identical wording on runs you plan to compare.")
                one, two, three = st.columns(3, gap="medium")
                run_id = one.text_input("Run / repetition ID", key=k("run_id"))
                material = one.text_input("Material / grade", key=k("material"))
                tool = one.text_input("Tool ID / condition", key=k("tool"))
                workpiece = two.text_input("Workpiece / part", key=k("workpiece"))
                coolant = two.text_input("Coolant state", key=k("coolant"))
                machine_state = two.text_input("Machine state", key=k("machine_state"))
                boundary = three.text_input("Measurement boundary", key=k("boundary"))
                meter = three.text_input("Meter / sensor ID", key=k("meter"))
                calibration_date = three.text_input("Calibration date", key=k("calibration_date"), placeholder="YYYY-MM-DD")

        outcome = {
            "accepted_parts": int(accepted), "total_parts": int(total), "quality_rule": quality_rule.strip(),
            "quality_status": quality_status.lower() if quality_status != "Not recorded" else "",
            "required_rate": float(required_rate),
            "boundary_energy_Wh": float(measured_energy) if measured_energy > 0 else None,
        }
        context = {
            "material": material.strip(), "tool": tool.strip(), "workpiece": workpiece.strip(),
            "coolant": coolant.strip(), "machine_state": machine_state.strip(), "boundary": boundary.strip(),
            "meter": meter.strip(), "calibration_date": calibration_date.strip(), "run_id": run_id.strip(),
        }
        draft = {**latest, "outcome": outcome, "context": context}
        blocking = []
        if accepted > total:
            blocking.append("Accepted parts cannot exceed total parts.")
        if not run_id.strip():
            blocking.append("Enter a run ID.")
        if calibration_date.strip() and not valid_calibration_date(calibration_date.strip()):
            blocking.append("Write the calibration date as YYYY-MM-DD, or leave it blank.")

        with side:
            with st.container(border=True):
                st.markdown("#### Linked estimate")
                st.markdown(
                    f'<div class="dss-result" style="border-left-color:{comp_color(latest["component"])};padding:.6rem .9rem">'
                    f'<div class="dss-result-label">{escape(comp_label(latest["component"]))} · {latest["inputs"]["Elapsed_Time_s"]:g} s</div>'
                    f'<div class="dss-display" style="font-size:1.8rem;font-weight:700">{latest["energy_Wh"]:.3f} Wh '
                    '<span style="font-size:.95rem;font-weight:500;color:#56646d">predicted</span></div></div>',
                    unsafe_allow_html=True)
                st.button("Change estimate", on_click=navigate_to, args=("Estimate",), use_container_width=True)
            with st.container(border=True):
                st.markdown("#### Ready to compare?")
                reasons = eligibility_reasons(draft)
                if reasons:
                    checklist([(False, r) for r in reasons])
                else:
                    checklist([(True, "This run meets every comparison requirement.")])
                for msg in blocking:
                    st.error(msg)
                if st.button("Save run", type="primary", use_container_width=True, disabled=bool(blocking)):
                    st.session_state.scenarios.append(draft)
                    st.session_state.record_form_version += 1
                    st.toast(f"{run_id.strip()} saved.", icon="✅")
                    st.rerun()
                st.caption("You can save an incomplete run. It stays out of comparisons until the list above is clear.")
            if scenarios:
                st.button(f"Compare {len(scenarios)} saved run{'s' if len(scenarios) != 1 else ''}",
                          on_click=navigate_to, args=("Compare runs",), use_container_width=True)

# ───────────────────────── 3 · Compare runs ─────────────────────────
elif page == "Compare runs":
    st.header("Compare measured runs")
    st.caption("Runs are ranked on measured energy per accepted part only when production and measurement context match.")
    groups = all_groups
    eligible = sum(qualifies(run) for run in scenarios)
    m1, m2, m3 = st.columns(3)
    m1.metric("Saved runs", len(scenarios))
    m2.metric("Eligible runs", eligible, help="Meets the entered quality, output, measurement, and traceability rules.")
    m3.metric("Matched sets", len(groups), help="Two or more eligible runs with identical context.")

    if scenarios:
        needs_attention = eligible < len(scenarios)
        with st.expander("Eligibility by run", expanded=needs_attention and not groups):
            rows = []
            for run in scenarios:
                reasons = eligibility_reasons(run)
                rows.append({"Run": run.get("context", {}).get("run_id", "(no ID)"),
                             "Status": "Eligible" if not reasons else "Needs attention",
                             "What to fix": "Ready to compare" if not reasons else "; ".join(reasons)})
            st.dataframe(rows, width="stretch", hide_index=True)

    if groups:
        component_options = list(dict.fromkeys(g[0]["component"] for g in groups))
        selected_component = (
            st.radio("Component", component_options, format_func=comp_label, horizontal=True, key="compare_component")
            if len(component_options) > 1 else component_options[0]
        )
        groups = [g for g in groups if g[0]["component"] == selected_component]
        options = [
            f"Set {i} · {comp_label(g[0]['component'])} · {g[0]['inputs']['Elapsed_Time_s']:g} s · "
            f"target {g[0]['outcome']['required_rate']:g}/h · {len(g)} runs"
            for i, g in enumerate(groups, start=1)
        ]
        choice = st.selectbox("Matched set", options) if len(options) > 1 else options[0]
        if len(options) == 1:
            st.caption(choice)
        group = groups[options.index(choice)]

        with st.container(border=True):
            st.markdown("#### What matters more?")
            objective_mode = st.radio(
                "Objective preset", ["Balanced", "Lowest energy", "Max output", "Custom"],
                horizontal=True, label_visibility="collapsed", key="objective_mode")
            preset = {"Balanced": 50, "Lowest energy": 75, "Max output": 25}
            energy_weight = (st.slider("Energy importance (%)", 0, 100, 50, 5, key="custom_energy_weight")
                             if objective_mode == "Custom" else preset[objective_mode])
            output_weight = 100 - energy_weight
            st.caption(f"Weighting: {energy_weight}% energy per accepted part · {output_weight}% accepted output. "
                       "Power factor is not included because the study data has no power-factor measurement.")

        intensities = {id(r): r["outcome"]["boundary_energy_Wh"] / r["outcome"]["accepted_parts"] for r in group}
        output_rates = {id(r): r["outcome"]["accepted_parts"] * 3600 / r["inputs"]["Elapsed_Time_s"] for r in group}
        lo_i, hi_i = min(intensities.values()), max(intensities.values())
        lo_r, hi_r = min(output_rates.values()), max(output_rates.values())
        ranked = []
        for run in group:
            e_score = 100.0 if hi_i == lo_i else 100 * (hi_i - intensities[id(run)]) / (hi_i - lo_i)
            o_score = 100.0 if hi_r == lo_r else 100 * (output_rates[id(run)] - lo_r) / (hi_r - lo_r)
            ranked.append({"run": run, "energy_score": e_score, "output_score": o_score,
                           "preference_score": (energy_weight * e_score + output_weight * o_score) / 100,
                           "intensity": intensities[id(run)], "output_rate": output_rates[id(run)]})
        ranked.sort(key=lambda r: (-r["preference_score"], r["intensity"], -r["output_rate"]))
        preferred = ranked[0]
        rec = preferred["run"]
        highest_intensity = hi_i
        diff_pct = 100 * (highest_intensity - preferred["intensity"]) / highest_intensity if highest_intensity > 0 else 0.0
        chips = "".join(
            f'<span class="dss-chip">{escape(n.replace("_", " "))} {v:g}</span>'
            for n, v in rec["inputs"].items() if n != "Elapsed_Time_s")
        st.markdown(
            '<div class="dss-winner"><div class="dss-winner-head"><span class="dss-badge">Preferred measured run</span>'
            f'<span class="dss-winner-score">Preference score {preferred["preference_score"]:.1f} / 100</span></div>'
            f'<div class="dss-winner-title">{escape(str(rec["context"].get("run_id", "Run")))}</div>'
            f'<div class="dss-chips">{chips}<span class="dss-chip">{rec["inputs"]["Elapsed_Time_s"]:g} s</span></div>'
            '<div class="dss-stats">'
            f'<div><div class="dss-stat-value">{preferred["intensity"]:.4f}</div><div class="dss-stat-label">Wh per accepted part</div></div>'
            f'<div><div class="dss-stat-value">{preferred["output_rate"]:.1f}</div><div class="dss-stat-label">accepted parts per hour</div></div>'
            f'<div><div class="dss-stat-value">{diff_pct:.1f}%</div><div class="dss-stat-label">less energy per part than the highest-intensity run</div></div>'
            '</div></div>',
            unsafe_allow_html=True,
        )

        # Trade-off chart: the best runs sit toward the bottom right.
        plot = pd.DataFrame([
            {"Run": r["run"]["context"]["run_id"], "out": r["output_rate"], "wh": r["intensity"],
             "score": r["preference_score"], "Preferred": "Preferred" if r is preferred else "Other"}
            for r in ranked])
        scatter = alt.Chart(plot).encode(
            x=alt.X("out:Q", title="Accepted output (parts/h)  →  higher is better", scale=alt.Scale(zero=False)),
            y=alt.Y("wh:Q", title="Wh per accepted part  ↓  lower is better", scale=alt.Scale(zero=False)),
            tooltip=[alt.Tooltip("Run:N"), alt.Tooltip("wh:Q", title="Wh / part", format=".4f"),
                     alt.Tooltip("out:Q", title="Parts / h", format=".1f"), alt.Tooltip("score:Q", title="Score", format=".1f")])
        points = scatter.mark_point(filled=True, opacity=1).encode(
            size=alt.Size("Preferred:N", scale=alt.Scale(domain=["Preferred", "Other"], range=[220, 90]), legend=None),
            color=alt.Color("Preferred:N", scale=alt.Scale(domain=["Preferred", "Other"], range=["#1E7A4D", "#7C8C96"]), legend=None))
        labels = scatter.mark_text(align="left", dx=9, dy=-8, fontSize=12, color="#1B2328").encode(text="Run:N")
        st.markdown("#### Energy and output trade-off")
        st.altair_chart((points + labels).properties(height=280))

        rows = []
        for rank, s in enumerate(ranked, start=1):
            run = s["run"]
            rows.append({
                "Rank": rank, "Run": run["context"]["run_id"], "Preference score": s["preference_score"],
                "Wh per accepted part": s["intensity"], "Accepted output (parts/h)": s["output_rate"],
                "Measured energy (Wh)": run["outcome"]["boundary_energy_Wh"], "Accepted parts": run["outcome"]["accepted_parts"],
                "Energy score": s["energy_score"], "Output score": s["output_score"],
                "Predicted component energy (Wh)": run["energy_Wh"],
                "Settings": ", ".join(f"{key.replace('_', ' ')}={value:g}" for key, value in run["inputs"].items() if key != "Elapsed_Time_s"),
            })
        st.dataframe(rows, width="stretch", hide_index=True, column_config={
            "Preference score": st.column_config.ProgressColumn("Preference score", min_value=0, max_value=100, format="%.1f"),
            "Wh per accepted part": st.column_config.NumberColumn(format="%.4f"),
            "Accepted output (parts/h)": st.column_config.NumberColumn(format="%.1f"),
            "Measured energy (Wh)": st.column_config.NumberColumn(format="%.2f"),
            "Energy score": st.column_config.NumberColumn(format="%.1f"),
            "Output score": st.column_config.NumberColumn(format="%.1f"),
            "Predicted component energy (Wh)": st.column_config.NumberColumn(format="%.3f"),
        })
        st.caption("Scores are relative to this matched set. They rank observed measurements; they are not an ML prediction or a validated optimizer.")

        with st.expander("Annual impact scenario (optional)"):
            st.caption("Illustrative: assumes the preferred run's measured output is sustained, compared with the highest-intensity run in this set.")
            t1, t2, t3 = st.columns(3)
            tariff = t1.number_input("Electricity tariff (₹/kWh)", min_value=0.0, value=8.5, step=0.1, key="impact_tariff")
            hours_per_day = t2.number_input("Operating hours / day", min_value=0.0, max_value=24.0, value=16.0, step=0.5, key="impact_hours")
            days_per_year = t3.number_input("Operating days / year", min_value=0, max_value=366, value=300, step=1, key="impact_days")
            annual_parts = preferred["output_rate"] * hours_per_day * days_per_year
            annual_kwh = max(0.0, highest_intensity - preferred["intensity"]) * annual_parts / 1000
            i1, i2, i3 = st.columns(3)
            i1.metric("Annual energy difference", f"{annual_kwh:,.0f} kWh")
            i2.metric("Annual cost difference", f"₹{annual_kwh * tariff:,.0f}")
            i3.metric("Assumed annual output", f"{annual_parts:,.0f} parts")
            st.caption("A schedule-based scenario from recorded runs. Not guaranteed savings or a forecast.")
        with st.expander("Why these runs are matched"):
            st.write("The runs share the same component, elapsed duration, output target, quality rule, material, tool, "
                     "workpiece, coolant, machine state, measurement boundary, meter, and calibration date. "
                     "Each passes the recorded quality rule and meets the output target.")
        with st.expander("How the preference score works"):
            st.write("Within the matched set, measured Wh per accepted part is scaled so the lowest scores 100 and the highest 0. "
                     "Accepted output is scaled so the highest scores 100 and the lowest 0. Your weights combine the two scores. "
                     "Changing the weights can change which recorded run is preferred; it does not predict a new setting.")
    else:
        st.write("")
        st.markdown('<div class="dss-empty"><b>No matched set yet.</b> To compare, you need two or more runs that:</div>',
                    unsafe_allow_html=True)
        checklist([
            (len(scenarios) >= 2, "Are saved (at least two)"),
            (eligible >= 2, "Are each eligible: passing quality, output met, energy measured, traceability complete"),
            (False, "Share the same component, elapsed time, quality rule, required output, and context wording"),
        ])
        st.button("Record a run", on_click=navigate_to, args=("Record a run",) if scenarios or st.session_state.latest else ("Estimate",),
                  type="primary")

    if scenarios:
        st.subheader("Run log")
        st.markdown('<div class="dss-note">Runs are held in this browser session only. Download the workbook before leaving or refreshing.</div>',
                    unsafe_allow_html=True)
        log = []
        for run in scenarios:
            oc = run.get("outcome", {})
            n_ok, measured = oc.get("accepted_parts"), oc.get("boundary_energy_Wh")
            log.append({
                "Run": run.get("context", {}).get("run_id", ""), "Component": comp_label(run["component"]),
                "Time (s)": run["inputs"].get("Elapsed_Time_s", 0), "Predicted (Wh)": run["energy_Wh"],
                "Quality": (oc.get("quality_status") or "—").capitalize(),
                "Accepted / total": f"{n_ok if n_ok is not None else ''} / {oc.get('total_parts', '')}",
                "Measured (Wh)": measured, "Wh per accepted part": measured / n_ok if measured and n_ok else None,
                "Eligible": "Yes" if qualifies(run) else "No"})
        st.dataframe(log, width="stretch", hide_index=True, column_config={
            "Predicted (Wh)": st.column_config.NumberColumn(format="%.3f"),
            "Measured (Wh)": st.column_config.NumberColumn(format="%.2f"),
            "Wh per accepted part": st.column_config.NumberColumn(format="%.4f")})

        export_items = []
        for run in scenarios:
            item = dss.predict(run["request"])
            item["outcome"], item["context"] = run.get("outcome", {}), run.get("context", {})
            export_items.append(item)
        workbook = BytesIO()
        export_xlsx(export_items, workbook)

        def remove_run(index: int) -> None:
            st.session_state.scenarios.pop(index)

        d, r1, r2 = st.columns([1.2, 1.6, 1])
        d.download_button("Download run log (.xlsx)", data=workbook.getvalue(), file_name="CNC_DSS_run_records.xlsx",
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          type="primary", use_container_width=True)
        names = [f"{i + 1}. {r.get('context', {}).get('run_id') or '(no ID)'}" for i, r in enumerate(scenarios)]
        to_remove = r1.selectbox("Remove a run", range(len(scenarios)), format_func=lambda i: names[i],
                                 label_visibility="collapsed", index=len(scenarios) - 1)
        r2.button("Remove selected run", on_click=remove_run, args=(to_remove,), use_container_width=True)
        with st.expander("Clear everything"):
            if st.button("Delete all saved runs"):
                st.session_state.scenarios = []
                st.rerun()

# ───────────────────────── Algorithm benchmark results ─────────────────────────
elif page == "Algorithm results":
    st.header("Machine-learning benchmark results")
    st.caption("Ten regression algorithms compared on the experimental datasets, separately for each CNC component.")
    result_path = ROOT / "benchmark_summary.csv"
    if not result_path.is_file():
        st.error("The benchmark results file is missing from this deployment.")
    else:
        benchmark = pd.read_csv(result_path)
        selected_component = st.selectbox("Machine component", ["X-axis", "Z-axis", "Spindle"], key="benchmark_component")
        component_results = (benchmark[benchmark["Component"] == selected_component]
                             .sort_values("Rank_by_Final_RMSE").copy())
        best = component_results.iloc[0]
        m1, m2, m3 = st.columns(3)
        m1.metric("Top-ranked algorithm", best["Algorithm"])
        m2.metric("Final-run RMSE", f"{best['Final_run_RMSE_Wh']:.3f} Wh", help="Lower is better")
        m3.metric("Final-run R²", f"{best['Final_run_R2']:.3f}", help="Closer to 1 indicates closer fit")
        display = component_results[["Rank_by_Final_RMSE", "Algorithm", "Final_run_RMSE_Wh",
                                     "Final_run_MAE_Wh", "Final_run_R2", "All_points_RMSE_Wh",
                                     "All_points_MAE_Wh", "All_points_R2"]].rename(columns={
            "Rank_by_Final_RMSE": "Rank", "Algorithm": "Algorithm",
            "Final_run_RMSE_Wh": "Final-run RMSE (Wh)", "Final_run_MAE_Wh": "Final-run MAE (Wh)",
            "Final_run_R2": "Final-run R²", "All_points_RMSE_Wh": "All-point RMSE (Wh)",
            "All_points_MAE_Wh": "All-point MAE (Wh)", "All_points_R2": "All-point R²"})
        st.markdown("#### All 10 algorithms")
        st.dataframe(display, width="stretch", hide_index=True, column_config={
            "Rank": st.column_config.NumberColumn(format="%d"),
            "Final-run RMSE (Wh)": st.column_config.NumberColumn(format="%.4f"),
            "Final-run MAE (Wh)": st.column_config.NumberColumn(format="%.4f"),
            "Final-run R²": st.column_config.NumberColumn(format="%.4f"),
            "All-point RMSE (Wh)": st.column_config.NumberColumn(format="%.4f"),
            "All-point MAE (Wh)": st.column_config.NumberColumn(format="%.4f"),
            "All-point R²": st.column_config.NumberColumn(format="%.4f"),
        })
        chart = alt.Chart(display).mark_bar(cornerRadiusEnd=4).encode(
            x=alt.X("Final-run RMSE (Wh):Q", title="Final-run RMSE (Wh) · lower is better"),
            y=alt.Y("Algorithm:N", sort="-x", title=None),
            color=alt.condition("datum.Rank == 1", alt.value("#087F75"), alt.value("#77909C")),
            tooltip=["Algorithm:N", alt.Tooltip("Final-run RMSE (Wh):Q", format=".4f"),
                     alt.Tooltip("Final-run MAE (Wh):Q", format=".4f"), alt.Tooltip("Final-run R²:Q", format=".4f")]
        ).properties(height=340)
        st.markdown("#### Final-run prediction error")
        st.altair_chart(chart, width="stretch")
        st.info("This is an additional exploratory comparison of ten fixed-setting regressors using five-fold GroupKFold by Run_ID. "
                "It is not the thesis's original nine-model condition-held-out/MCDM selection. These results are from the study data, "
                "not external industrial validation.")
        st.caption("Benchmark comparison only: it does not replace the selected models currently loaded in the DSS or apply settings to the machine.")

# ───────────────────────── Validation & evidence ─────────────────────────
elif page == "Validation & evidence":
    st.header("Validation and research evidence")
    st.caption("Final selected models evaluated on held-out operating conditions on the study machine.")
    evidence = pd.DataFrame(FINAL_VALIDATION)
    c1, c2, c3 = st.columns(3)
    c1.metric("Recorded time samples", "3,347")
    c2.metric("Retained experimental runs", "80")
    c3.metric("Component conditions", "28")
    st.markdown("#### Final model results")
    st.dataframe(evidence, width="stretch", hide_index=True, column_config={
        "Endpoint R²": st.column_config.NumberColumn(format="%.6f"),
        "Endpoint RMSE (Wh)": st.column_config.NumberColumn(format="%.6f"),
        "Endpoint MAE (Wh)": st.column_config.NumberColumn(format="%.6f"),
        "Time-only baseline RMSE (Wh)": st.column_config.NumberColumn(format="%.6f"),
        "RMSE reduction (%)": st.column_config.NumberColumn(format="%.3f"),
    })
    plotdata = evidence.melt(id_vars=["Component"], value_vars=["Endpoint RMSE (Wh)", "Time-only baseline RMSE (Wh)"],
                             var_name="Evaluation", value_name="RMSE (Wh)")
    baseline_chart = alt.Chart(plotdata).mark_bar().encode(
        x=alt.X("Component:N", title=None), y=alt.Y("RMSE (Wh):Q", title="Endpoint RMSE (Wh)"),
        color=alt.Color("Evaluation:N", title="Model comparison"), xOffset="Evaluation:N",
        tooltip=["Component:N", "Evaluation:N", alt.Tooltip("RMSE (Wh):Q", format=".4f")]
    ).properties(height=320)
    st.markdown("#### Comparison with the time-only reference")
    st.altair_chart(baseline_chart, width="stretch")
    st.info("The validation is post-selection, same-machine leave-one-condition-out (LOCO). The table reports endpoint prediction errors, not measured energy savings. The baseline is the time-only linear reference.")
    with st.expander("How to interpret uncertainty"):
        st.write("The thesis reports bootstrap intervals for aggregate nested-model error. Those intervals are not individual-run prediction intervals and are not transferred to these final selected models. This DSS has no calibrated prediction interval for a new run.")
    st.caption("Source: thesis Chapter 6, final model and baseline summary. The 10-algorithm page is a separate exploratory run-grouped benchmark.")

# ───────────────────────── Research methodology ─────────────────────────
elif page == "Research methodology":
    st.header("Research methodology")
    st.caption("The thesis workflow from controlled experiments to a validated decision support prototype.")

    stages = [
        ("01", "Experimental investigation", "Run controlled trials and record machine settings, energy and outcomes."),
        ("02", "Data preparation & energy estimation", "Prepare trial records and cumulative component-energy targets."),
        ("03", "Machine-learning benchmarking", "Compare candidate estimators for each machine component."),
        ("04", "Hyperparameter optimisation", "Tune candidate model settings using the training data."),
        ("05", "Grouped validation", "Evaluate generalisation across grouped runs on the study machine."),
        ("06", "MCDM decision matrix", "Organise model performance criteria in a multi-criteria matrix."),
        ("07", "Objective & consensus weighting", "Apply the objective and consensus weights defined in the thesis."),
        ("08", "Model ranking", "Rank candidate estimators using the weighted criteria."),
        ("09", "Sensitivity analysis", "Check whether rankings change when criteria or weights vary."),
        ("10", "Final model selection", "Select the final component models: X Linear, Z Ridge and Spindle KNN."),
        ("11", "DSS implementation & validation", "Integrate the selected models and validate the prototype within its stated scope."),
    ]
    positions = {1: (0, 0), 2: (1, 0), 3: (2, 0), 4: (2, 1), 5: (1, 1), 6: (0, 1),
                 7: (0, 2), 8: (1, 2), 9: (2, 2), 10: (2, 3), 11: (1, 3)}
    cards = []
    for number, title, detail in stages:
        x, y = positions[int(number)]
        cards.append(
            f'<div style="grid-column:{x + 1};grid-row:{y + 1};background:#fff;border:1px solid #D5DCE0;'
            f'border-radius:14px;padding:18px 20px;min-height:132px;box-shadow:0 2px 8px #1720330a">'
            f'<div style="color:#087F75;font-size:.78rem;font-weight:800;letter-spacing:.12em">STAGE {number}</div>'
            f'<div style="color:#111A2E;font-size:1.04rem;font-weight:750;margin:.48rem 0">{escape(title)}</div>'
            f'<div style="color:#56646d;font-size:.9rem;line-height:1.45">{escape(detail)}</div></div>'
        )
    st.markdown(
        '<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px">' + ''.join(cards) + '</div>',
        unsafe_allow_html=True,
    )
    st.markdown("### How to read this workflow")
    st.write("The research proceeds across the first row from experiments through benchmarking, then follows a serpentine path through optimisation, validation, multi-criteria ranking and sensitivity analysis before final model selection and DSS validation.")
    note_a, note_b = st.columns(2, gap="medium")
    with note_a.container(border=True):
        st.markdown("**What this methodology represents**")
        st.write("It documents the full research process used to develop the thesis models and decision support system.")
    with note_b.container(border=True):
        st.markdown("**What the live app does**")
        st.write("The app loads the selected models to estimate component energy. It does not rerun model benchmarking, hyperparameter optimisation, thesis MCDM weighting or sensitivity analysis. Its Compare runs preference score is a separate ranking of matched measured runs.")
    st.info("Validation scope: post-selection, same-machine grouped validation (LOCO); this is not independent external industrial validation.")

# ───────────────────────── About ─────────────────────────
elif page == "About":
    st.header("About this research tool")
    st.caption("The models estimate cumulative component-labelled electrical energy on the study machine.")
    tab_models, tab_how, tab_limits = st.tabs(["Models", "How it works", "Limits"])
    with tab_models:
        for column, (component, package) in zip(st.columns(3, gap="medium"), model_details.items()):
            with column.container(border=True):
                st.markdown(f'<div style="height:5px;border-radius:3px;background:{comp_color(component)};margin-bottom:.6rem"></div>',
                            unsafe_allow_html=True)
                st.subheader(comp_label(component))
                st.markdown(f"**{package['model_name']}**")
                st.caption(f"{package.get('trained_observations', '—')} time records · "
                           f"{package.get('trained_runs', '—')} runs · {package.get('trained_conditions', '—')} conditions")
                st.write("Inputs: " + ", ".join(FIELD_LABELS.get(f, f) for f in package["features"]))
    with tab_how:
        st.markdown("##### Estimates")
        st.write("The app loads the research model for the chosen component, checks inputs against the observed marginal ranges, "
                 "and estimates cumulative energy in Wh. The curve is constrained to start at zero and never decrease.")
        st.write("The X-axis model uses elapsed time only. Speed and feed are shown as context and do not change its prediction.")
        st.markdown("##### Comparisons")
        st.write("Comparisons use only matched, measured runs. A preference score combines normalized measured energy per accepted part "
                 "and measured accepted output, using weights you choose. It ranks this run group; it is not produced by machine "
                 "learning and does not predict a new setting. The data has no power factor. The models do not predict quality, "
                 "accepted parts, or throughput.")
    with tab_limits:
        st.write("Validation is retrospective on one study machine and is not independent industrial validation. "
                 "No calibrated prediction intervals are available. The records do not establish that component-labelled "
                 "energy isolates one motor or equals whole-machine energy. Some measurement details and factor units "
                 "remain unresolved. Input ranges do not prove that every joint setting combination was tested.")
        st.write("This is an advisory research prototype. It has no machine connection and issues no machine commands.")

st.divider()
st.caption("CNC Energy Decision Support · advisory research prototype · no machine control")
