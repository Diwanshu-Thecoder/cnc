from __future__ import annotations

from datetime import date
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
    .block-container {max-width: 1500px; padding-top: 1rem; padding-bottom: 3rem;}
    [data-testid="stAppViewContainer"] {background: #f2f4f6;}
    [data-testid="stHeader"] {background: transparent;}
    [data-testid="stToolbar"] {right: 1rem;}
    h1, h2, h3 {letter-spacing: -.025em; color: #172733;}
    h1 {font-size: 2.05rem !important; margin: .25rem 0 .15rem !important;}
    h2 {font-size: 1.5rem !important;}
    p, label, .stCaption {color: #52616c;}
    div[data-testid="stRadio"] > label {font-weight: 650; color: #253744;}
    div[role="radiogroup"] {gap: .4rem;}
    div[role="radiogroup"] label {
        background: #e9edf0; border: 1px solid #d5dde2; border-radius: 8px;
        padding: .42rem .72rem; transition: all .15s ease;
    }
    div[role="radiogroup"] label:has(input:checked) {
        background: #b9602c; border-color: #b9602c; color: #fff;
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
    .dss-topbar {background:#172733;border-radius:12px;padding:.95rem 1.2rem;color:#fff;margin-bottom:.8rem;}
    .dss-topbar-title {font-weight:750;font-size:1.05rem;letter-spacing:.01em;color:#fff;}
    .dss-topbar-sub {font-size:.76rem;color:#bcc8cf;margin-top:.15rem;}
    .dss-tag {
        display: inline-block;
        color: #ffe8d6;
        background: rgba(185,96,44,.2);
        border: 1px solid rgba(238,165,119,.38);
        padding: .28rem .58rem;
        border-radius: 999px;
        font-size: .72rem;
        font-weight: 600;
    }
    .dss-muted {color: #5c6d7a;}
    .dss-step {color:#a75529;font-size:.7rem;font-weight:750;letter-spacing:.12em;text-transform:uppercase;}
    .dss-result-number {font-size:3.25rem;line-height:1;font-weight:760;letter-spacing:-.05em;color:#a75529;}
    .dss-result-unit {font-size:1rem;color:#65717a;font-weight:600;margin-left:.35rem;}
    .dss-note {background:#f7f1eb;border-left:3px solid #b9602c;padding:.65rem .8rem;
        border-radius:0 8px 8px 0;color:#53483f;font-size:.86rem;}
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


brand, status = st.columns([4, 2])
with brand:
    st.markdown(
        '<div class="dss-topbar"><div class="dss-topbar-title">CNC ENERGY DECISION SUPPORT</div>'
        '<div class="dss-topbar-sub">Operator workspace · component energy study</div></div>',
        unsafe_allow_html=True,
    )
with status:
    st.markdown(
        '<div class="dss-topbar" style="text-align:right"><span class="dss-tag">RESEARCH MODEL</span>'
        '<div class="dss-topbar-sub" style="margin-top:.45rem">Manual data · no machine connection</div></div>',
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

state_a, state_b, state_c = st.columns([1, 1, 2])
state_a.metric("Research model", "Loaded", help="Research estimators loaded for this session.")
state_b.metric("Run records", len(st.session_state.scenarios))
state_c.metric("Machine connection", "Not connected", help="This app has no live sensor feed or machine control.")


if page == "Estimate":
    st.markdown('<div class="dss-step">01 / Scenario estimate</div>', unsafe_allow_html=True)
    st.header("Explore an operating scenario")
    st.caption("Choose a component, adjust the study settings, then estimate its cumulative energy.")

    entry, result_panel = st.columns([0.95, 1.05], gap="large")
    with entry.container(border=True):
        st.markdown('<div class="dss-step">Choose what to examine</div>', unsafe_allow_html=True)
        component = st.radio("Machine component", list(metadata.keys()), horizontal=True, key="component")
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
    st.caption("Compare measured energy per accepted part only when the production and measurement context match.")
    scenarios = st.session_state.scenarios
    groups = matched_groups(scenarios)
    eligible = sum(qualifies(run) for run in scenarios)
    metric_a, metric_b, metric_c = st.columns(3)
    metric_a.metric("Run records", len(scenarios))
    metric_b.metric("Eligible runs", eligible, help="Meets the entered quality, output, measurement, and traceability rules.")
    metric_c.metric("Matched sets", len(groups), help="Two or more comparable measured runs with matching context.")

    if scenarios:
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

    if groups:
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
        best, highest = group[0], group[-1]
        best_intensity = best["outcome"]["boundary_energy_Wh"] / best["outcome"]["accepted_parts"]
        highest_intensity = highest["outcome"]["boundary_energy_Wh"] / highest["outcome"]["accepted_parts"]
        difference = (1 - best_intensity / highest_intensity) * 100 if highest_intensity else 0.0

        st.success(
            f"Lowest observed intensity in this matched set: **{best_intensity:.3f} Wh per accepted part**. "
            f"Run **{best['context']['run_id']}** is {difference:.1f}% below the highest qualifying run in this set. "
            "Treat this as an observed result to validate, not an automatic machine recommendation."
        )
        st.markdown("**Settings used in the lowest-intensity run**")
        setting_cols = st.columns(max(1, len(best["inputs"])))
        for column, (name, value) in zip(setting_cols, best["inputs"].items()):
            column.metric(name.replace("_", " "), f"{value:g}")
        rows = []
        for run in group:
            outcome = run["outcome"]
            accepted_count = outcome["accepted_parts"]
            rows.append(
                {
                    "Run": run["context"]["run_id"],
                    "Measured energy (Wh)": outcome["boundary_energy_Wh"],
                    "Accepted parts": accepted_count,
                    "Measured Wh / accepted part": outcome["boundary_energy_Wh"] / accepted_count,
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
    else:
        st.info(
            "No matched set is ready. Record at least two runs with the same component, elapsed duration, "
            "quality rule, minimum output, and run context. Each run needs measured boundary energy, a passing "
            "quality result, accepted parts, and complete traceability information."
        )

    if scenarios:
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
            "The comparison uses measured boundary energy divided by accepted parts. It only ranks recorded runs "
            "when component, elapsed duration, output target, quality rule, material, tool, workpiece, coolant, "
            "machine state, measurement boundary, meter, and calibration date match. The models do not predict "
            "quality, accepted parts, or throughput."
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
