from __future__ import annotations

from datetime import date
from html import escape
from io import BytesIO
from pathlib import Path

import streamlit as st

from app import DSS, export_xlsx

ROOT = Path(__file__).resolve().parent
PAGES = ["Estimate", "Record a run", "Compare runs", "About"]

st.set_page_config(
    page_title="CNC Energy DSS",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1500px; padding-top: 1.15rem; padding-bottom: 3rem;}
    [data-testid="stAppViewContainer"] {background: #f7f9fc;}
    [data-testid="stHeader"] {background: transparent;}
    [data-testid="stToolbar"] {right: 1rem;}
    h1, h2, h3 {letter-spacing: -.025em; color: #172733;}
    h1 {font-size: 2.05rem !important; margin: .25rem 0 .15rem !important;}
    h2 {font-size: 1.5rem !important;}
    p, label, .stCaption {color: #52616c;}
    div[data-testid="stRadio"] > label {font-weight: 650; color: #253744;}
    div[role="radiogroup"] {gap: .4rem;}
    div[role="radiogroup"] label {
        background: #ffffff; border: 1px solid #dce4ee; border-radius: 9px;
        padding: .48rem .8rem; transition: all .15s ease;
    }
    div[role="radiogroup"] label:has(input:checked) {
        background: #111a2e; border-color: #111a2e; color: #fff;
    }
    .st-key-objective_mode div[role="radiogroup"] label:has(input:checked) {
        background: #087f75; border-color: #087f75; color: #fff;
    }
    div[data-testid="stFormSubmitButton"] button, .stButton button, .stDownloadButton button {
        border-radius: 10px; font-weight: 650; min-height: 2.8rem;
    }
    input, textarea, [data-baseweb="select"] > div {border-radius: 9px !important;}
    [data-testid="stDataFrame"] {border: 1px solid #d8e0e5; border-radius: 10px; overflow: hidden;}
    [data-testid="stMetric"] {
        background: #fff;
        border: 1px solid #dbe2e7;
        border-radius: 12px;
        padding: .9rem 1rem;
        box-shadow: 0 2px 8px rgba(24, 42, 54, .035);
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #dbe2e7;
        border-radius: 14px;
        background: #ffffff;
        box-shadow: 0 3px 14px rgba(24, 42, 54, .035);
    }
    .dss-topbar {background:#ffffff;border:1px solid #dce4ee;border-radius:14px;padding:1.05rem 1.25rem;color:#111a2e;margin-bottom:.7rem;display:flex;justify-content:space-between;align-items:center;gap:1rem;}
    .dss-topbar-title {font-weight:760;font-size:1.55rem;letter-spacing:-.025em;color:#111a2e;}
    .dss-topbar-sub {font-size:.9rem;color:#64748b;margin-top:.2rem;}
    .dss-topbar-status {text-align:right;white-space:nowrap;}
    .dss-tag {
        display: inline-block;
        color: #087f75;
        background: #e8f5f2;
        border: 1px solid #bfe2dc;
        padding: .28rem .58rem;
        border-radius: 999px;
        font-size: .72rem;
        font-weight: 600;
    }
    .dss-muted {color: #5c6d7a;}
    .dss-step {color:#087f75;font-size:.7rem;font-weight:750;letter-spacing:.12em;text-transform:uppercase;}
    .dss-result-number {font-size:3.25rem;line-height:1;font-weight:760;letter-spacing:-.05em;color:#087f75;}
    .dss-result-unit {font-size:1rem;color:#65717a;font-weight:600;margin-left:.35rem;}
    .dss-note {background:#e8f5f2;border-left:3px solid #087f75;padding:.65rem .8rem;
        border-radius:0 8px 8px 0;color:#334e5c;font-size:.86rem;}
    .dss-recommend {background:linear-gradient(115deg,#10182b,#1c2d4a);border-radius:18px;
        padding:1.45rem 1.6rem;color:#fff;margin:.9rem 0 1.1rem;box-shadow:0 10px 24px rgba(17,26,46,.16);}
    .dss-recommend-kicker {color:#5ee0c5;font-weight:750;font-size:.8rem;letter-spacing:.1em;text-transform:uppercase;}
    .dss-recommend-title {color:white;font-size:1.65rem;font-weight:760;line-height:1.2;margin:.55rem 0 .3rem;}
    .dss-recommend-sub {color:#c5cfdd;font-size:.95rem;}
    .dss-recommend-grid {display:grid;grid-template-columns:1fr 1fr;gap:.7rem;margin-top:1rem;}
    .dss-recommend-stat {background:rgba(255,255,255,.10);border-radius:11px;padding:.85rem 1rem;}
    .dss-recommend-label {color:#c5cfdd;font-size:.82rem;}
    .dss-recommend-value {color:white;font-size:1.4rem;font-weight:740;margin-top:.15rem;}
    .dss-impact {background:#f5f8fb;border:1px solid #dce4ee;border-radius:14px;padding:1rem 1.15rem;}
    .dss-weight-grid {display:grid;grid-template-columns:1fr 1fr;gap:.85rem;margin-top:.8rem;}
    .dss-weight-card {background:#f7f9fc;border:1px solid #e1e8f0;border-radius:12px;padding:.95rem 1rem;}
    .dss-weight-head {display:flex;justify-content:space-between;align-items:center;color:#34445b;font-weight:650;}
    .dss-weight-value {color:#087f75;font-size:1.2rem;font-weight:760;}
    .dss-weight-track {height:11px;background:#e4e7eb;border-radius:99px;margin-top:.7rem;overflow:hidden;}
    .dss-weight-fill {height:100%;background:#087f75;border-radius:99px;}
    .dss-micro {font-size:.78rem;color:#61717a;}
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

if "latest" not in st.session_state:
    st.session_state.latest = None
if "scenarios" not in st.session_state:
    st.session_state.scenarios = []
if "record_form_version" not in st.session_state:
    st.session_state.record_form_version = 0
if "page_nav" not in st.session_state:
    st.session_state.page_nav = PAGES[0]

metadata = dss.metadata()
model_details = dss.models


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
        reasons.append("Quality result must be Pass")
    required_rate = outcome.get("required_rate", 0)
    if required_rate <= 0:
        reasons.append("Enter a required output above zero")
    if (outcome.get("boundary_energy_Wh") or 0) <= 0:
        reasons.append("Enter measured boundary energy")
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
    if any(
        len({run.get("outcome", {}).get(key) for run in group}) != 1
        for key in criteria
    ):
        return False
    context_fields = (
        "material", "tool", "workpiece", "coolant", "machine_state",
        "boundary", "meter", "calibration_date",
    )
    return all(
        len({str(run.get("context", {}).get(key, "")).strip().lower() for run in group}) == 1
        for key in context_fields
    )


def matched_groups(scenarios: list[dict]) -> list[list[dict]]:
    grouped: dict[tuple, list[dict]] = {}
    for run in scenarios:
        outcome = run.get("outcome", {})
        key = (
            run["component"],
            run["inputs"].get("Elapsed_Time_s"),
            outcome.get("required_rate"),
            outcome.get("quality_rule"),
        )
        grouped.setdefault(key, []).append(run)
    groups = [
        group for group in grouped.values()
        if len(group) >= 2 and same_context(group) and all(qualifies(run) for run in group)
    ]
    for group in groups:
        group.sort(
            key=lambda run: run["outcome"]["boundary_energy_Wh"]
            / run["outcome"]["accepted_parts"]
        )
    return groups


st.markdown(
    '<div class="dss-topbar"><div><div class="dss-topbar-title">Machinery Parameter Optimizer</div>'
    '<div class="dss-topbar-sub">Rank experimentally measured settings by energy and accepted output. Research decision support.</div></div>'
    '<div class="dss-topbar-status"><span class="dss-tag">RESEARCH PROTOTYPE</span>'
    '<div class="dss-topbar-sub" style="margin-top:.45rem">Manual data · no machine connection</div></div></div>',
    unsafe_allow_html=True,
)

page = st.radio(
    "Workflow",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
    key="page_nav",
)
st.divider()

if page == "Estimate":
    st.markdown('<div class="dss-step">01 / Scenario estimate</div>', unsafe_allow_html=True)
    st.header("Explore an operating scenario")
    st.caption("Choose a component, adjust the study settings, then estimate its cumulative energy.")

    entry, result_panel = st.columns([0.95, 1.05], gap="large")
    with entry.container(border=True):
        st.markdown('<div class="dss-step">Choose what to examine</div>', unsafe_allow_html=True)
        component = st.radio(
            "Machine component",
            list(metadata.keys()),
            format_func=lambda value: {
                "Z-axis": "Z-Axis Feed Drive",
                "X-axis": "X-Axis Feed Drive",
                "Spindle": "Spindle Motor",
            }.get(value, value),
            horizontal=True,
            key="component",
        )
        model_info = metadata[component]
        st.markdown(f'<div class="dss-note">Model in use: <b>{model_info["model"]}</b></div>', unsafe_allow_html=True)
        st.markdown("#### Operating settings")
        st.caption("All values must stay within the ranges measured in the study.")

        field_labels = {
            "Elapsed_Time_s": "Elapsed time (seconds)",
            "Nominal_Time_s": "Nominal time setting (seconds)",
            "Speed_RPM": "Speed setting (rpm)",
            "Feed_Rate": "Feed setting (unit as recorded)",
        }
        values = {}
        model_fields = list(model_info["features"])
        context_fields = [field for field in model_info["bounds"] if field not in model_fields]
        with st.form("scenario_form", border=False):
            st.markdown("**Model inputs**")
            input_columns = st.columns(2, gap="medium")
            for index, field in enumerate(model_fields):
                bounds = model_info["bounds"][field]
                low, high = bounds
                default = min(max(20.0, low), high) if field == "Elapsed_Time_s" else low
                step = 0.1 if field == "Feed_Rate" else 1.0
                with input_columns[index % 2]:
                    values[field] = st.number_input(
                        field_labels.get(field, field),
                        min_value=float(low), max_value=float(high),
                        value=float(default), step=step,
                        key=f"input_{component}_{field}",
                    )
                    st.caption(f"Observed study range: {low:g}–{high:g}")
            if context_fields:
                with st.expander("Additional settings · context only for this model", expanded=False):
                    st.caption("These values are checked against study limits but do not change this model's prediction.")
                    context_columns = st.columns(2, gap="medium")
                    for index, field in enumerate(context_fields):
                        low, high = model_info["bounds"][field]
                        step = 0.1 if field == "Feed_Rate" else 1.0
                        with context_columns[index % 2]:
                            values[field] = st.number_input(
                                field_labels.get(field, field),
                                min_value=float(low), max_value=float(high),
                                value=float(low), step=step,
                                key=f"input_{component}_{field}",
                            )
                            st.caption(f"Observed study range: {low:g}–{high:g}")
            if "Elapsed_Time_s" in model_info["bounds"] and "Nominal_Time_s" in model_info["bounds"]:
                st.caption("Elapsed time is the estimate duration. Nominal time is a separate machine setting.")
            submitted = st.form_submit_button(
                "Estimate cumulative energy", type="primary", use_container_width=True
            )

    request = {"component": component, **values}
    if submitted:
        try:
            result = dss.predict(request)
            result["request"] = request
            st.session_state.latest = result
        except Exception as exc:
            st.session_state.latest = None
            st.error(str(exc))

    latest = st.session_state.latest
    with result_panel.container(border=True):
        st.markdown('<div class="dss-step">Your estimate</div>', unsafe_allow_html=True)
        if latest and latest.get("request") == request:
            st.markdown(
                f'<div style="padding:.8rem 0 .4rem"><span class="dss-result-number">{latest["energy_Wh"]:.3f}</span>'
                '<span class="dss-result-unit">Wh</span></div>', unsafe_allow_html=True
            )
            st.caption(
                f"Cumulative energy · {latest['component']} · {latest['inputs']['Elapsed_Time_s']:g} seconds · "
                f"{latest['energy_kWh']:.5f} kWh"
            )
            st.warning(
                "Inputs are within individual observed study ranges. This does not confirm that the combined setting was tested."
            )
            chart = {
                "Elapsed time (s)": [point[0] for point in latest["curve"]],
                "Cumulative energy (Wh)": [point[1] for point in latest["curve"]],
            }
            st.line_chart(
                chart,
                x="Elapsed time (s)",
                y="Cumulative energy (Wh)",
                height=285,
            )
            with st.expander("How to read this estimate"):
                st.write("The line shows predicted cumulative energy for the selected component as elapsed time increases.")
                st.write(f"Model inputs: {', '.join(latest['features'])}.")
                st.write(f"Output safeguard adjusted {latest['guard_changes']} curve points.")
                st.caption(latest["status"])
            st.button(
                "Continue to measured run log",
                on_click=navigate_to,
                args=("Record a run",),
                use_container_width=True,
            )
        elif latest:
            st.info("The scenario has changed since the last estimate. Estimate again to refresh the result.")
        else:
            st.info("Your estimate will appear here after you submit a scenario.")
            st.markdown("**This tool estimates**")
            st.write("Cumulative energy for one component, in Wh and kWh.")
            st.markdown("**It does not estimate**")
            st.write("Part quality, throughput, whole-machine energy, or future savings.")

    with st.expander("Study limits", expanded=False):
        st.write(
            "This is a retrospective research model for one study machine. Its input ranges are marginal ranges; "
            "they do not establish that every combination was tested. The energy response is component-labelled "
            "and is not verified as isolated motor or whole-machine energy. No calibrated prediction intervals are available."
        )

elif page == "Record a run":
    st.markdown('<div class="dss-step">02 / Measurement log</div>', unsafe_allow_html=True)
    st.header("Record measured results")
    st.caption("Capture what happened on the machine. Production and quality values are measured, not model predictions.")
    latest = st.session_state.latest
    if not latest:
        st.info("Create an energy estimate first. The run record will be linked to that scenario.")
        st.button("Go to estimate", on_click=navigate_to, args=("Estimate",))
    else:
        summary, _ = st.columns([1, 2])
        with summary.container(border=True):
            st.markdown("**Linked estimate**")
            st.write(
                f"{latest['component']} · {latest['model']} · "
                f"{latest['energy_Wh']:.3f} Wh predicted at "
                f"{latest['inputs']['Elapsed_Time_s']:g} seconds"
            )
        st.subheader("Run outcome")
        st.caption("Start with actual part counts and the quality check used for this run.")
        version = st.session_state.record_form_version
        with st.form(f"outcome_form_{version}", border=True):
            left, middle, right = st.columns(3, gap="large")
            with left:
                accepted = st.number_input("Accepted parts", min_value=0, step=1, value=0, key=f"accepted_{version}")
                total = st.number_input("Total parts made", min_value=0, step=1, value=0, key=f"total_{version}")
                run_id = st.text_input("Run / repetition ID", key=f"run_id_{version}")
            with middle:
                quality_rule = st.text_input(
                    "Quality rule checked",
                    placeholder="e.g. drawing revision and surface-finish limit",
                    key=f"quality_rule_{version}",
                )
                quality_status = st.selectbox(
                    "Quality result", ["Not recorded", "Pass", "Fail"], key=f"quality_status_{version}"
                )
            with right:
                required_rate = st.number_input(
                    "Required output (parts/hour)", min_value=0.0, step=1.0, value=0.0,
                    help="A value above zero is required for a constrained comparison.", key=f"required_rate_{version}"
                )
                measured_energy = st.number_input(
                    "Measured energy at declared boundary (Wh)", min_value=0.0, step=0.1, value=0.0,
                    help="The comparison uses measured energy, not the component model estimate.", key=f"measured_energy_{version}"
                )

            with st.expander("Measurement traceability", expanded=False):
                st.caption("Use the same descriptions for runs you intend to compare.")
                one, two, three = st.columns(3, gap="large")
                with one:
                    material = st.text_input("Material / grade", key=f"material_{version}")
                    tool = st.text_input("Tool ID / condition", key=f"tool_{version}")
                    workpiece = st.text_input("Workpiece / part", key=f"workpiece_{version}")
                with two:
                    coolant = st.text_input("Coolant state", key=f"coolant_{version}")
                    machine_state = st.text_input("Machine state", key=f"machine_state_{version}")
                    boundary = st.text_input("Measurement boundary", key=f"boundary_{version}")
                with three:
                    meter = st.text_input("Meter / sensor ID", key=f"meter_{version}")
                    calibration_date = st.text_input(
                        "Calibration date", placeholder="YYYY-MM-DD", key=f"calibration_date_{version}"
                    )
            saved = st.form_submit_button("Save run", type="primary", use_container_width=True)

        if saved:
            if accepted > total:
                st.error("Accepted parts cannot exceed total parts made.")
            elif not run_id.strip():
                st.error("Enter a run or repetition ID for traceability.")
            elif calibration_date.strip() and not valid_calibration_date(calibration_date.strip()):
                st.error("Enter the calibration date as YYYY-MM-DD, or leave it blank if unknown.")
            else:
                outcome = {
                    "accepted_parts": int(accepted),
                    "total_parts": int(total),
                    "quality_rule": quality_rule.strip(),
                    "quality_status": quality_status.lower() if quality_status != "Not recorded" else "",
                    "required_rate": float(required_rate),
                    "boundary_energy_Wh": float(measured_energy) if measured_energy > 0 else None,
                }
                context = {
                    "material": material.strip(), "tool": tool.strip(), "workpiece": workpiece.strip(),
                    "coolant": coolant.strip(), "machine_state": machine_state.strip(),
                    "boundary": boundary.strip(), "meter": meter.strip(),
                    "calibration_date": calibration_date.strip(), "run_id": run_id.strip(),
                }
                scenario = dict(latest)
                scenario["outcome"] = outcome
                scenario["context"] = context
                st.session_state.scenarios.append(scenario)
                st.session_state.record_form_version += 1
                st.toast(f"Run {run_id.strip()} saved.", icon="✅")
                st.rerun()

elif page == "Compare runs":
    st.markdown('<div class="dss-step">03 / Evidence review</div>', unsafe_allow_html=True)
    st.header("Compare measured runs")
    st.caption("Balance measured energy per accepted part with accepted output, within a matched production context.")
    scenarios = st.session_state.scenarios
    groups = matched_groups(scenarios)
    eligible = sum(qualifies(run) for run in scenarios)

    if groups:
        component_options = list(dict.fromkeys(group[0]["component"] for group in groups))
        selected_component = st.radio(
            "Machine component",
            component_options,
            format_func=lambda value: {
                "Z-axis": "Z-Axis Feed Drive",
                "X-axis": "X-Axis Feed Drive",
                "Spindle": "Spindle Motor",
            }.get(value, value),
            horizontal=True,
            key="compare_component",
        )
        groups = [group for group in groups if group[0]["component"] == selected_component]
        options = []
        for index, group in enumerate(groups, start=1):
            first = group[0]
            rate = first["outcome"]["required_rate"]
            options.append(
                f"Set {index} · {first['component']} · {first['inputs']['Elapsed_Time_s']:g} s · "
                f"target {rate:g}/h · {len(group)} runs"
            )
        choice = st.selectbox("Matched comparison set", options)
        group = groups[options.index(choice)]
        with st.container(border=True):
            st.markdown("#### Objective preset")
            st.caption("Choose how to rank only the measured runs in this matched set.")
            objective_mode = st.radio(
                "Objective preset",
                ["Balanced (50/50)", "Lowest energy (75/25)", "Max output (25/75)", "Custom"],
                horizontal=True,
                label_visibility="collapsed",
                key="objective_mode",
            )
            preset_energy_weight = {
                "Balanced (50/50)": 50,
                "Lowest energy (75/25)": 75,
                "Max output (25/75)": 25,
            }
            if objective_mode == "Custom":
                energy_weight = st.slider("Energy importance", 0, 100, 50, 5, key="custom_energy_weight")
            else:
                energy_weight = preset_energy_weight[objective_mode]
            output_weight = 100 - energy_weight
            st.markdown(
                '<div class="dss-weight-grid">'
                f'<div class="dss-weight-card"><div class="dss-weight-head"><span>Energy efficiency</span>'
                f'<span class="dss-weight-value">{energy_weight}%</span></div><div class="dss-weight-track">'
                f'<div class="dss-weight-fill" style="width:{energy_weight}%"></div></div></div>'
                f'<div class="dss-weight-card"><div class="dss-weight-head"><span>Accepted output</span>'
                f'<span class="dss-weight-value">{output_weight}%</span></div><div class="dss-weight-track">'
                f'<div class="dss-weight-fill" style="width:{output_weight}%"></div></div></div></div>',
                unsafe_allow_html=True,
            )
        st.caption(
            "Power factor is not included because the current study data does not contain a measured power-factor response."
        )

        intensities = {
            id(run): run["outcome"]["boundary_energy_Wh"] / run["outcome"]["accepted_parts"]
            for run in group
        }
        output_rates = {
            id(run): run["outcome"]["accepted_parts"] * 3600 / run["inputs"]["Elapsed_Time_s"]
            for run in group
        }
        min_intensity, max_intensity = min(intensities.values()), max(intensities.values())
        min_rate, max_rate = min(output_rates.values()), max(output_rates.values())
        ranked = []
        for run in group:
            energy_score = (
                100.0 if max_intensity == min_intensity
                else 100 * (max_intensity - intensities[id(run)]) / (max_intensity - min_intensity)
            )
            output_score = (
                100.0 if max_rate == min_rate
                else 100 * (output_rates[id(run)] - min_rate) / (max_rate - min_rate)
            )
            preference_score = (energy_weight * energy_score + output_weight * output_score) / 100
            ranked.append(
                {
                    "run": run,
                    "energy_score": energy_score,
                    "output_score": output_score,
                    "preference_score": preference_score,
                    "intensity": intensities[id(run)],
                    "output_rate": output_rates[id(run)],
                }
            )
        ranked.sort(key=lambda row: (-row["preference_score"], row["intensity"], -row["output_rate"]))
        preferred = ranked[0]
        recommended = preferred["run"]
        highest_intensity = max(intensities.values())
        energy_difference_pct = (
            100 * (highest_intensity - preferred["intensity"]) / highest_intensity
            if highest_intensity > 0 else 0.0
        )
        setting_text = " · ".join(
            f"{name.replace('_', ' ')} {value:g}"
            for name, value in recommended["inputs"].items()
            if name != "Elapsed_Time_s"
        ) or "No additional recorded settings"
        run_id_safe = escape(str(recommended["context"].get("run_id", "Run")))
        settings_safe = escape(setting_text)
        st.markdown(
            '<div class="dss-recommend">'
            f'<div class="dss-recommend-kicker">#1 preferred measured run · {preferred["preference_score"]:.1f} / 100</div>'
            f'<div class="dss-recommend-title">{run_id_safe} · {settings_safe}</div>'
            f'<div class="dss-recommend-sub">Observed at {recommended["inputs"]["Elapsed_Time_s"]:g} s · '
            f'{energy_weight}% energy / {output_weight}% accepted output weighting · '
            f'{energy_difference_pct:.1f}% lower energy per accepted part than the highest-intensity run in this set</div>'
            '<div class="dss-recommend-grid">'
            f'<div class="dss-recommend-stat"><div class="dss-recommend-label">Measured energy intensity</div>'
            f'<div class="dss-recommend-value">{preferred["intensity"]:.4f} Wh / accepted part</div></div>'
            f'<div class="dss-recommend-stat"><div class="dss-recommend-label">Measured accepted output</div>'
            f'<div class="dss-recommend-value">{preferred["output_rate"]:.1f} parts / hour</div></div>'
            '</div></div>',
            unsafe_allow_html=True,
        )
        st.caption(
            "Preference score is normalized within this matched set. It ranks observed measurements; it is not an ML prediction or validated optimizer."
        )

        with st.container(border=True):
            impact_title, impact_basis = st.columns([1, 1])
            with impact_title:
                st.markdown("#### Annual shop-floor impact")
            with impact_basis:
                st.caption("Scenario vs. highest-intensity matched run")
            st.caption(
                "Illustrative comparison assuming the preferred run's measured accepted-output rate is sustained."
            )
            tariff_col, hours_col, days_col = st.columns(3)
            with tariff_col:
                tariff = st.number_input("Electricity tariff (₹/kWh)", min_value=0.0, value=8.5, step=0.1, key="impact_tariff")
            with hours_col:
                hours_per_day = st.number_input("Operating hours / day", min_value=0.0, max_value=24.0, value=16.0, step=0.5, key="impact_hours")
            with days_col:
                days_per_year = st.number_input("Operating days / year", min_value=0, max_value=366, value=300, step=1, key="impact_days")
            saved_intensity = max(0.0, highest_intensity - preferred["intensity"])
            annual_parts = preferred["output_rate"] * hours_per_day * days_per_year
            annual_kwh = saved_intensity * annual_parts / 1000
            annual_cost = annual_kwh * tariff
            impact_a, impact_b, impact_c = st.columns(3)
            impact_a.metric("Illustrative annual energy difference", f"{annual_kwh:,.0f} kWh")
            impact_b.metric("Illustrative annual cost difference", f"₹{annual_cost:,.0f}")
            impact_c.metric("Assumed annual output", f"{annual_parts:,.0f} parts")
            st.caption("Schedule-based scenario calculations from recorded runs, not guaranteed savings or a forecast.")

        rows = []
        for rank, score_row in enumerate(ranked, start=1):
            run = score_row["run"]
            outcome = run["outcome"]
            accepted_count = outcome["accepted_parts"]
            rows.append(
                {
                    "Preference rank": rank,
                    "Run": run["context"]["run_id"],
                    "Measured energy (Wh)": outcome["boundary_energy_Wh"],
                    "Accepted parts": accepted_count,
                    "Measured Wh / accepted part": score_row["intensity"],
                    "Accepted output (parts/h)": score_row["output_rate"],
                    "Energy score": score_row["energy_score"],
                    "Output score": score_row["output_score"],
                    "Preference score": score_row["preference_score"],
                    "Predicted component energy (Wh)": run["energy_Wh"],
                    "Settings": ", ".join(
                        f"{key.replace('_', ' ')}={value:g}"
                        for key, value in run["inputs"].items() if key != "Elapsed_Time_s"
                    ),
                }
            )
        st.dataframe(rows, width="stretch", hide_index=True)
        with st.expander("Why these runs are matched"):
            st.write(
                "The runs share the same component, elapsed duration, output target, quality rule, material, tool, "
                "workpiece, coolant, machine state, measurement boundary, meter, and calibration date. "
                "Each must pass the recorded quality rule and meet the output target."
            )
        with st.expander("How the preference score is calculated"):
            st.write(
                "Within the selected matched set, energy intensity is linearly normalized so lower measured Wh per "
                "accepted part scores higher. Accepted output is normalized so higher measured parts per hour scores "
                "higher. The selected weights combine those two relative scores on a 0–100 scale. Changing the weights "
                "can change the preferred recorded run; it does not predict a new setting."
            )
    else:
        with st.container(border=True):
            st.markdown('<div class="dss-step">Measured data required</div>', unsafe_allow_html=True)
            st.subheader("No matched runs ready to rank")
            st.write(
                "Record at least two real runs with the same component, duration, quality rule, output target, "
                "and measurement context. Each must include measured boundary energy, passing quality, accepted "
                "parts, and traceability details."
            )
            st.caption("The preferred run and annualized comparison are calculated only from your matched measurements.")
            st.button(
                "Record a measured run",
                on_click=navigate_to,
                args=("Record a run",),
                type="primary",
            )

    if scenarios:
        overview_a, overview_b, overview_c = st.columns(3)
        overview_a.metric("Run records", len(scenarios))
        overview_b.metric("Eligible runs", eligible, help="Meets the entered quality, output, measurement, and traceability rules.")
        overview_c.metric("Matched sets", len(matched_groups(scenarios)), help="Two or more comparable measured runs with matching context.")
        with st.expander("Comparison eligibility by run"):
            eligibility_rows = []
            for run in scenarios:
                reasons = eligibility_reasons(run)
                eligibility_rows.append(
                    {
                        "Run": run.get("context", {}).get("run_id", "(no ID)"),
                        "Status": "Eligible" if not reasons else "Needs attention",
                        "What to fix": "Ready to compare" if not reasons else "; ".join(reasons),
                    }
                )
            st.dataframe(eligibility_rows, width="stretch", hide_index=True)
        st.subheader("Run log")
        st.warning("These records are held in this browser session only. Download the workbook before leaving or refreshing.")
        all_rows = []
        for run in scenarios:
            outcome = run.get("outcome", {})
            elapsed = run["inputs"].get("Elapsed_Time_s", 0)
            accepted_count = outcome.get("accepted_parts")
            measured = outcome.get("boundary_energy_Wh")
            all_rows.append(
                {
                    "Run": run.get("context", {}).get("run_id", ""),
                    "Component": run["component"],
                    "Time (s)": elapsed,
                    "Predicted (Wh)": run["energy_Wh"],
                    "Quality": outcome.get("quality_status", ""),
                    "Accepted / total": f"{accepted_count if accepted_count is not None else ''} / {outcome.get('total_parts', '')}",
                    "Measured (Wh)": measured,
                    "Measured Wh / accepted part": measured / accepted_count if measured and accepted_count else None,
                    "Eligible": "Yes" if qualifies(run) else "No",
                }
            )
        st.dataframe(all_rows, width="stretch", hide_index=True)
        export_items = []
        for run in scenarios:
            item = dss.predict(run["request"])
            item["outcome"] = run.get("outcome", {})
            item["context"] = run.get("context", {})
            export_items.append(item)
        workbook = BytesIO()
        export_xlsx(export_items, workbook)
        left, right = st.columns([1, 3])
        left.download_button(
            "Download run log",
            data=workbook.getvalue(),
            file_name="CNC_DSS_run_records.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        if right.button("Clear this session's run log"):
            st.session_state.scenarios = []
            st.rerun()
        st.caption("Records stay in this browser session. Download the workbook before closing or refreshing the app.")

elif page == "About":
    st.markdown('<div class="dss-step">04 / Research notes</div>', unsafe_allow_html=True)
    st.header("About this research tool")
    st.caption("The models estimate cumulative component-labelled electrical energy from the study machine.")

    card_columns = st.columns(3, gap="medium")
    for column, (component, package) in zip(card_columns, model_details.items()):
        with column.container(border=True):
            st.subheader(component)
            st.markdown(f"**{package['model_name']}**")
            st.caption(
                f"{package.get('trained_observations', '—')} time records · "
                f"{package.get('trained_runs', '—')} runs · "
                f"{package.get('trained_conditions', '—')} conditions"
            )
            st.write("Inputs: " + ", ".join(package["features"]))

    with st.expander("How the estimate works"):
        st.write(
            "The app loads the selected research model for the chosen component, checks the inputs against the "
            "observed marginal ranges, and estimates cumulative energy in Wh. The output curve is constrained "
            "to start at zero and remain non-negative and non-decreasing."
        )
        st.write(
            "The X-axis model uses elapsed time only. The displayed speed and feed values are context for that model; "
            "they do not change its prediction."
        )
    with st.expander("How run comparisons work"):
        st.write(
            "The comparison uses only matched measured runs. A user-selected preference score combines normalized "
            "measured energy per accepted part and measured accepted output. The score ranks this run group; it is "
            "not produced by a machine-learning model and does not predict a new setting. The current data does not "
            "include power factor. The models do not predict quality, accepted parts, or throughput."
        )
    with st.expander("Research limits"):
        st.write(
            "Validation is retrospective on one study machine and is not independent industrial validation. "
            "No calibrated prediction intervals are available. The records do not establish that component-labelled "
            "energy isolates one motor or equals whole-machine energy. Some measurement details and factor units "
            "remain unresolved. Input ranges do not prove that every joint setting combination was tested."
        )
        st.write("The app is an advisory research prototype. It has no machine connection and issues no machine commands.")

st.divider()
st.caption("CNC Energy DSS · advisory research prototype · no machine control")
