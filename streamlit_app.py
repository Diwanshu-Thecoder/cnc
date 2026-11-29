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
    .block-container {max-width: 1440px; padding-top: 1.4rem; padding-bottom: 3.5rem;}
    [data-testid="stAppViewContainer"] {background: #edf2f2;}
    [data-testid="stHeader"] {background: transparent;}
    [data-testid="stToolbar"] {right: 1rem;}
    h1, h2, h3 {letter-spacing: -.035em; color: #142c35;}
    h1 {font-size: 2.45rem !important;}
    h2 {font-size: 1.65rem !important;}
    p, label, .stCaption {color: #52666a;}
    div[data-testid="stRadio"] > label {font-weight: 650; color: #20383e;}
    div[role="radiogroup"] {gap: .4rem;}
    div[role="radiogroup"] label {
        background: #e2e9e8; border: 1px solid #d2dcda; border-radius: 10px;
        padding: .46rem .8rem; transition: all .15s ease;
    }
    div[role="radiogroup"] label:has(input:checked) {
        background: #173c3b; border-color: #173c3b; color: #fff;
    }
    div[data-testid="stFormSubmitButton"] button, .stButton button, .stDownloadButton button {
        border-radius: 10px; font-weight: 650; min-height: 2.8rem;
    }
    input, textarea, [data-baseweb="select"] > div {border-radius: 9px !important;}
    [data-testid="stDataFrame"] {border: 1px solid #dae3e2; border-radius: 12px; overflow: hidden;}
    [data-testid="stMetric"] {
        background: #fff;
        border: 1px solid #e1e8e6;
        border-radius: 14px;
        padding: 1rem 1.1rem;
        box-shadow: 0 3px 14px rgba(22, 48, 54, .035);
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #dce5e3;
        border-radius: 18px;
        background: #ffffff;
        box-shadow: 0 5px 22px rgba(22, 48, 54, .035);
    }
    .dss-hero {
        background: linear-gradient(112deg, #153b3b 0%, #1d5551 62%, #2d7164 100%);
        border-radius: 24px; padding: 1.7rem 2rem 1.55rem; color: white;
        margin: .35rem 0 1.2rem; box-shadow: 0 12px 34px rgba(15, 58, 55, .16);
    }
    .dss-hero-kicker {font-size: .72rem; letter-spacing: .16em; text-transform: uppercase;
        color: #b8d7cc; font-weight: 700; margin-bottom: .55rem;}
    .dss-hero-title {font-size: 2rem; line-height: 1.16; letter-spacing: -.04em;
        font-weight: 740; color: #fff; margin: 0;}
    .dss-hero-copy {color: #d6e7df; margin: .5rem 0 0; font-size: .98rem;}
    .dss-brand {font-weight: 700; color: #163047; margin: 0;}
    .dss-tag {
        display: inline-block;
        color: #e3f5ed;
        background: rgba(255,255,255,.12);
        border: 1px solid rgba(255,255,255,.18);
        padding: .3rem .65rem;
        border-radius: 999px;
        font-size: .8rem;
        font-weight: 600;
    }
    .dss-muted {color: #5c6d7a;}
    .dss-step {color:#8aa5a1;font-size:.76rem;font-weight:750;letter-spacing:.13em;text-transform:uppercase;}
    .dss-result-number {font-size:3.4rem;line-height:1;font-weight:760;letter-spacing:-.055em;color:#173c3b;}
    .dss-result-unit {font-size:1rem;color:#657878;font-weight:600;margin-left:.35rem;}
    .dss-note {background:#f1f6f4;border-left:3px solid #398174;padding:.7rem .85rem;
        border-radius:0 9px 9px 0;color:#516865;font-size:.9rem;}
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


def qualifies(run: dict) -> bool:
    outcome = run.get("outcome", {})
    context = run.get("context", {})
    elapsed = run["inputs"].get("Elapsed_Time_s", 0)
    accepted = outcome.get("accepted_parts", 0)
    return bool(
        accepted > 0
        and outcome.get("total_parts", 0) >= accepted
        and outcome.get("quality_rule")
        and outcome.get("quality_status") == "pass"
        and outcome.get("required_rate", 0) > 0
        and (outcome.get("boundary_energy_Wh") or 0) > 0
        and elapsed > 0
        and accepted * 3600 / elapsed >= outcome["required_rate"]
        and all(
            context.get(key)
            for key in (
                "material", "tool", "workpiece", "coolant", "machine_state",
                "boundary", "meter", "calibration_date", "run_id",
            )
        )
    )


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
    '<section class="dss-hero"><div class="dss-hero-kicker">CNC ENERGY · DECISION SUPPORT</div>'
    '<div class="dss-hero-title">Find the energy picture<br>behind every machine run.</div>'
    '<div class="dss-hero-copy">Estimate component energy, record measured outcomes, and compare like-for-like runs.</div>'
    '<div style="margin-top:1rem"><span class="dss-tag">RESEARCH PROTOTYPE</span></div></section>',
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
        with st.form("scenario_form", border=False):
            input_columns = st.columns(2, gap="medium")
            for index, (field, bounds) in enumerate(model_info["bounds"].items()):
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
                    use_note = "Model input" if field in model_info["features"] else "Context only for this model"
                    st.caption(f"Study range {low:g}–{high:g} · {use_note}")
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
                    "Minimum output (parts/hour)", min_value=0.0, step=1.0, value=0.0,
                    help="A value above zero is required for a constrained comparison.", key=f"required_rate_{version}"
                )
                measured_energy = st.number_input(
                    "Measured energy at declared boundary (Wh)", min_value=0.0, step=0.1, value=0.0,
                    help="The comparison uses measured energy, not the component model estimate.", key=f"measured_energy_{version}"
                )

            with st.expander("Run and measurement context", expanded=True):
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
                    run_id = st.text_input("Run / repetition ID", key=f"run_id_{version}")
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
    metric_b.metric("Runs meeting comparison rules", eligible)
    metric_c.metric("Matched sets", len(groups))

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
            f"Lowest measured intensity in this set: **{best_intensity:.3f} Wh per accepted part**. "
            f"It is {difference:.1f}% below the highest qualifying run in this matched set. "
            "Validate again before adopting a setting."
        )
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
