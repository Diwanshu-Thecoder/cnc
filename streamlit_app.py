from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

import streamlit as st

from app import DSS, export_xlsx

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="CNC Energy DSS",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1420px; padding-top: 1.7rem; padding-bottom: 3rem;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128, 139, 150, .18);}
    [data-testid="stMetric"] {
        background: var(--secondary-background-color);
        border: 1px solid rgba(128, 139, 150, .18);
        padding: .9rem 1rem;
        border-radius: .8rem;
    }
    .dss-hero {
        padding: 1.55rem 1.8rem;
        border-radius: 1rem;
        color: #f6fbff;
        background: linear-gradient(118deg, #102c43 0%, #155d60 100%);
        margin-bottom: 1.1rem;
    }
    .dss-eyebrow {font-size: .78rem; letter-spacing: .12em; text-transform: uppercase; opacity: .82; margin: 0 0 .35rem 0;}
    .dss-title {font-size: 2rem; line-height: 1.15; font-weight: 700; margin: 0;}
    .dss-subtitle {font-size: 1rem; opacity: .9; margin: .45rem 0 0 0;}
    .dss-section-note {color: #536577; margin-top: -.5rem;}
    .dss-model-pill {
        display: inline-block;
        padding: .3rem .65rem;
        border-radius: 999px;
        background: rgba(21, 93, 96, .1);
        color: #155d60;
        font-size: .85rem;
        font-weight: 600;
    }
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

metadata = dss.metadata()
model_details = dss.models
pages = ["Estimate energy", "Record a run", "Compare runs", "Study details"]

st.sidebar.markdown("## CNC Energy DSS")
st.sidebar.caption("Research prototype · advisory use")
page = st.sidebar.radio("Workspace", pages, label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption("Selected research models")
for component, details in metadata.items():
    st.sidebar.markdown(f"**{component}**  \n{details['model']}")
st.sidebar.info("This tool does not connect to or control a CNC machine.")

st.markdown(
    """
    <div class="dss-hero">
      <p class="dss-eyebrow">Energy estimation · production evidence · scenario review</p>
      <p class="dss-title">CNC Energy Decision Support</p>
      <p class="dss-subtitle">Estimate component energy, record real run outcomes, and compare matched production trials.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.warning(
    "Research prototype: energy estimates are for the study machine and recorded operating domain. "
    "The models do not predict quality or throughput and do not send machine commands."
)


def current_request(component: str, values: dict) -> dict:
    return {"component": component, **values}


def prediction_is_current(result: dict | None, request: dict) -> bool:
    return bool(result and result.get("request") == request)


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
        and outcome.get("boundary_energy_Wh", 0) > 0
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
    outcome_keys = ("quality_rule", "required_rate")
    if any(
        len({run.get("outcome", {}).get(key) for run in group}) != 1
        for key in outcome_keys
    ):
        return False
    context_keys = (
        "material", "tool", "workpiece", "coolant", "machine_state",
        "boundary", "meter", "calibration_date",
    )
    return all(
        len({str(run.get("context", {}).get(key, "")).strip().lower() for run in group}) == 1
        for key in context_keys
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
    result = [
        group for group in grouped.values()
        if len(group) >= 2 and same_context(group) and all(qualifies(run) for run in group)
    ]
    for group in result:
        group.sort(
            key=lambda run: run["outcome"]["boundary_energy_Wh"]
            / run["outcome"]["accepted_parts"]
        )
    return result


if page == "Estimate energy":
    st.header("Estimate component energy")
    st.markdown(
        '<p class="dss-section-note">Choose a component and enter an operating scenario from the study range.</p>',
        unsafe_allow_html=True,
    )
    component = st.selectbox("CNC component", list(metadata.keys()), key="component")
    details = metadata[component]
    package = model_details[component]
    st.markdown(f'<span class="dss-model-pill">Selected estimator · {details["model"]}</span>', unsafe_allow_html=True)
    st.write("")
    st.caption(
        "Enter the actual elapsed duration you want to estimate. The nominal time setting is a separate field. "
        "Values shown below are observed marginal ranges, not proof that every combination was tested."
    )

    values = {}
    labels = {
        "Elapsed_Time_s": "Elapsed time (s)",
        "Nominal_Time_s": "Recorded nominal time (s)",
        "Speed_RPM": "Recorded speed setting (rpm)",
        "Feed_Rate": "Recorded feed setting (unit as recorded)",
    }
    with st.form("scenario_form", border=True):
        columns = st.columns(2, gap="large")
        for index, (field, bounds) in enumerate(details["bounds"].items()):
            low, high = bounds
            default = min(max(20.0, low), high) if field == "Elapsed_Time_s" else low
            step = 0.1 if field == "Feed_Rate" else 1.0
            with columns[index % 2]:
                values[field] = st.number_input(
                    labels.get(field, field),
                    min_value=float(low),
                    max_value=float(high),
                    value=float(default),
                    step=step,
                    key=f"input_{component}_{field}",
                )
                role = "used by model" if field in details["features"] else "context only; not used by this model"
                st.caption(f"Observed range: {low:g}–{high:g} · {role}")
        submitted = st.form_submit_button("Estimate energy", type="primary", use_container_width=True)

    request = current_request(component, values)
    if submitted:
        try:
            result = dss.predict(request)
            result["request"] = request
            st.session_state.latest = result
        except Exception as exc:
            st.error(str(exc))

    latest = st.session_state.latest
    if latest and prediction_is_current(latest, request):
        st.subheader("Estimated result")
        left, middle, right = st.columns(3)
        left.metric("Component energy", f"{latest['energy_Wh']:.3f} Wh")
        middle.metric("Equivalent", f"{latest['energy_kWh']:.5f} kWh")
        right.metric("Estimator", latest["model"])
        chart_data = {
            "Elapsed time (s)": [point[0] for point in latest["curve"]],
            "Cumulative energy (Wh)": [point[1] for point in latest["curve"]],
        }
        st.line_chart(
            chart_data,
            x="Elapsed time (s)",
            y="Cumulative energy (Wh)",
            height=330,
        )
        with st.expander("Prediction details"):
            st.write(f"Model inputs: {', '.join(latest['features'])}")
            st.write(f"Output safeguard adjustments: {latest['guard_changes']} curve points")
            st.caption(latest["status"])
    elif latest:
        st.info("The inputs have changed since the last estimate. Estimate again to refresh the result.")
    else:
        st.info("Enter a scenario and select **Estimate energy** to see the predicted cumulative energy curve.")

elif page == "Record a run":
    st.header("Record measured production results")
    st.markdown(
        '<p class="dss-section-note">Log what happened during the real CNC run. These values are measurements, not model predictions.</p>',
        unsafe_allow_html=True,
    )
    latest = st.session_state.latest
    if not latest:
        st.info("First create an estimate in **Estimate energy**. The recorded run will be linked to that scenario.")
    else:
        request = latest["request"]
        st.info(
            f"Linked scenario: **{latest['component']}** · {latest['energy_Wh']:.3f} Wh estimated · "
            f"elapsed time {latest['inputs']['Elapsed_Time_s']:g} s."
        )
        st.subheader("Production and quality")
        with st.form("outcome_form", border=True):
            a, b, c = st.columns(3, gap="large")
            with a:
                accepted = st.number_input("Accepted parts", min_value=0, step=1, value=0, key="accepted_parts")
                total = st.number_input("Total parts produced", min_value=0, step=1, value=0, key="total_parts")
            with b:
                quality_rule = st.text_input(
                    "Quality rule checked",
                    placeholder="For example, drawing revision and tolerance",
                    key="quality_rule",
                )
                quality_status = st.selectbox(
                    "Measured quality result", ["Not recorded", "Pass", "Fail"], key="quality_status"
                )
            with c:
                required_rate = st.number_input(
                    "Minimum required output (parts/hour)", min_value=0.0, step=1.0, value=0.0,
                    help="Enter a value above zero for a run to qualify for constrained comparisons.",
                    key="required_rate",
                )
                measured_energy = st.number_input(
                    "Measured energy at declared boundary (Wh)", min_value=0.0, step=0.1, value=0.0,
                    help="Use a measured value for the defined boundary. Predicted component energy is not a substitute.",
                    key="measured_energy",
                )

            with st.expander("Run and measurement context", expanded=True):
                st.caption("Complete the matching fields consistently for runs you want to compare.")
                one, two, three = st.columns(3, gap="large")
                with one:
                    material = st.text_input("Material and grade", key="material")
                    tool = st.text_input("Tool ID and condition", key="tool")
                    workpiece = st.text_input("Workpiece / part ID", key="workpiece")
                with two:
                    coolant = st.text_input("Coolant state", key="coolant")
                    machine_state = st.text_input("Machine state", key="machine_state")
                    boundary = st.text_input("Measurement boundary", key="boundary")
                with three:
                    meter = st.text_input("Meter / sensor ID", key="meter")
                    calibration_date = st.text_input(
                        "Calibration date", placeholder="YYYY-MM-DD", key="calibration_date"
                    )
                    run_id = st.text_input("Run / repetition ID", key="run_id")
            record = st.form_submit_button("Save measured run", type="primary", use_container_width=True)

        if record:
            if accepted > total:
                st.error("Accepted parts cannot exceed total parts produced.")
            elif not run_id.strip():
                st.error("Enter a run or repetition ID so this record can be traced.")
            elif calibration_date.strip() and not valid_calibration_date(calibration_date.strip()):
                st.error("Use the calibration date format YYYY-MM-DD, or leave it blank if unknown.")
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
                scenario["request"] = request
                scenario["outcome"] = outcome
                scenario["context"] = context
                st.session_state.scenarios.append(scenario)
                st.success(f"Saved run {run_id.strip()}.")

elif page == "Compare runs":
    st.header("Compare matched runs")
    st.markdown(
        '<p class="dss-section-note">Compare measured energy per accepted part only when quality, output, and run context match.</p>',
        unsafe_allow_html=True,
    )
    scenarios = st.session_state.scenarios
    groups = matched_groups(scenarios)
    eligible_count = sum(qualifies(run) for run in scenarios)
    m1, m2, m3 = st.columns(3)
    m1.metric("Recorded runs", len(scenarios))
    m2.metric("Runs meeting comparison rules", eligible_count)
    m3.metric("Matched comparison sets", len(groups))

    if groups:
        choices = []
        for index, group in enumerate(groups, start=1):
            first = group[0]
            choices.append(
                f"Set {index} · {first['component']} · {first['inputs']['Elapsed_Time_s']:g} s · "
                f"{len(group)} matched runs"
            )
        selected = st.selectbox("Choose a matched set", choices)
        group = groups[choices.index(selected)]
        best, highest = group[0], group[-1]
        best_rate = best["outcome"]["boundary_energy_Wh"] / best["outcome"]["accepted_parts"]
        highest_rate = highest["outcome"]["boundary_energy_Wh"] / highest["outcome"]["accepted_parts"]
        improvement = (1 - best_rate / highest_rate) * 100 if highest_rate else 0.0
        st.success(
            f"Lowest measured intensity in this matched set: **{best_rate:.3f} Wh per accepted part**. "
            f"That is {improvement:.1f}% below the highest qualifying run in this set. "
            "Treat this as a comparison of recorded runs, then validate the setting again before adoption."
        )
        rows = []
        for run in group:
            outcome = run["outcome"]
            accepted = outcome["accepted_parts"]
            rows.append(
                {
                    "Run": run["context"]["run_id"],
                    "Component": run["component"],
                    "Measured energy (Wh)": outcome["boundary_energy_Wh"],
                    "Accepted parts": accepted,
                    "Measured Wh / accepted part": outcome["boundary_energy_Wh"] / accepted,
                    "Predicted component energy (Wh)": run["energy_Wh"],
                    "Settings": ", ".join(
                        f"{key.replace('_', ' ')}={value:g}"
                        for key, value in run["inputs"].items() if key != "Elapsed_Time_s"
                    ),
                }
            )
        st.dataframe(rows, width="stretch", hide_index=True)
        with st.expander("What makes these runs comparable?"):
            st.write(
                "The set requires the same component, elapsed duration, minimum output rate, quality rule, "
                "material, tool, workpiece, coolant, machine state, measurement boundary, meter, and calibration date. "
                "Every included run must pass the recorded quality check, meet the output target, and include measured energy."
            )
    else:
        st.info(
            "No matched set is ready. Record at least two runs with the same component, elapsed duration, "
            "quality rule, required output, and measurement context. Each run needs a passing quality result, "
            "measured boundary energy, accepted parts, and complete traceability fields."
        )

    if scenarios:
        st.subheader("All recorded runs")
        all_rows = []
        for index, run in enumerate(scenarios, start=1):
            outcome = run.get("outcome", {})
            elapsed = run["inputs"].get("Elapsed_Time_s", 0)
            accepted = outcome.get("accepted_parts")
            energy = outcome.get("boundary_energy_Wh")
            all_rows.append(
                {
                    "Run": run.get("context", {}).get("run_id", f"Run {index}"),
                    "Component": run["component"],
                    "Elapsed (s)": elapsed,
                    "Predicted energy (Wh)": run["energy_Wh"],
                    "Quality result": outcome.get("quality_status", ""),
                    "Accepted / total": f"{accepted if accepted is not None else ''} / {outcome.get('total_parts', '')}",
                    "Measured energy (Wh)": energy,
                    "Measured Wh / accepted part": energy / accepted if energy and accepted else None,
                    "Comparison eligible": "Yes" if qualifies(run) else "No",
                }
            )
        st.dataframe(all_rows, width="stretch", hide_index=True)
        output_results = []
        for run in scenarios:
            item = dss.predict(run["request"])
            item["outcome"] = run.get("outcome", {})
            item["context"] = run.get("context", {})
            output_results.append(item)
        book = BytesIO()
        export_xlsx(output_results, book)
        st.download_button(
            "Download run log and energy curves",
            data=book.getvalue(),
            file_name="CNC_DSS_run_records.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        if st.button("Clear all session records"):
            st.session_state.scenarios = []
            st.rerun()
        st.caption("Run records are held in this browser session. Download the workbook before closing or refreshing the app.")

elif page == "Study details":
    st.header("About the research models")
    st.markdown(
        '<p class="dss-section-note">The estimates come from retrospective experiments on one study machine.</p>',
        unsafe_allow_html=True,
    )
    cards = st.columns(3, gap="medium")
    for column, (component, package) in zip(cards, model_details.items()):
        with column:
            column.subheader(component)
            column.metric("Selected model", package["model_name"])
            column.caption(
                f"{package.get('trained_observations', '—')} time records · "
                f"{package.get('trained_runs', '—')} runs · "
                f"{package.get('trained_conditions', '—')} conditions"
            )
            column.write("Model inputs")
            column.code("\n".join(package["features"]), language=None)

    st.subheader("How to interpret an estimate")
    st.markdown(
        """
        - The output is cumulative **component-labelled energy** in Wh for the selected elapsed time.
        - It is not a measurement of isolated motor energy or whole-machine energy.
        - The X-axis model uses elapsed time only. Speed and feed do not change its prediction.
        - Non-negative, non-decreasing curve safeguards are applied after model prediction.
        - Input limits are observed marginal ranges; they do not prove every combination inside them was tested.
        """
    )
    st.subheader("Study and software limits")
    st.markdown(
        """
        - Validation is retrospective and limited to the original study machine and recorded conditions. It is not independent industrial validation.
        - No calibrated prediction intervals are available.
        - The models do not predict part quality, accepted output, throughput, tool wear, or future machine performance.
        - Production comparisons use user-entered measured outcomes and measured energy. They describe qualifying recorded runs; they do not guarantee future results.
        - The measurement boundary, sensor setup, calibration evidence, and some factor units remain unresolved in the source records.
        - This is a research decision aid. It has no machine connection and issues no machine commands.
        """
    )
