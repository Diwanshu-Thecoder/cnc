from __future__ import annotations

from io import BytesIO
from pathlib import Path

import streamlit as st

from app import DSS, export_xlsx

ROOT = Path(__file__).resolve().parent

st.set_page_config(page_title="CNC Energy DSS", page_icon="⚙️", layout="wide")

@st.cache_resource
def load_dss():
    model_dir = ROOT / "models"
    if not (model_dir / "manifest.json").is_file():
        model_dir = ROOT
    return DSS(model_dir)

try:
    dss = load_dss()
except Exception as exc:
    st.error(f"The research models could not be loaded: {exc}")
    st.stop()

st.title("CNC Energy Decision Support")
st.caption("Research prototype · predicts component energy and records measured production outcomes · no machine control")
st.info("The energy models do not predict part quality or throughput. Constrained comparisons use the measured run outcomes and measured energy you enter below.")

if "latest" not in st.session_state:
    st.session_state.latest = None
if "scenarios" not in st.session_state:
    st.session_state.scenarios = []

metadata = dss.metadata()

st.header("1. Predict a scenario")
component = st.selectbox("Component", list(metadata.keys()), key="component")
model = metadata[component]
inputs = {}
with st.form("predict_form"):
    cols = st.columns(2)
    for i, (field, bounds) in enumerate(model["bounds"].items()):
        low, high = bounds
        label = {
            "Elapsed_Time_s": "Elapsed time (s)",
            "Nominal_Time_s": "Nominal time (s)",
            "Speed_RPM": "Speed setting (rpm)",
            "Feed_Rate": "Feed setting (unit as recorded)",
        }.get(field, field)
        default = min(max(20.0, low), high) if field == "Elapsed_Time_s" else low
        step = 0.1 if field == "Feed_Rate" else 1.0
        with cols[i % 2]:
            inputs[field] = st.number_input(label, min_value=float(low), max_value=float(high), value=float(default), step=step, key=f"input_{component}_{field}")
            st.caption(f"Observed marginal range: {low:g}–{high:g}" + (" · context only for this model" if field not in model["features"] else ""))
    submitted = st.form_submit_button("Predict cumulative energy", type="primary")

if submitted:
    request = {"component": component, **inputs}
    try:
        result = dss.predict(request)
        result["request"] = request
        st.session_state.latest = result
    except Exception as exc:
        st.session_state.latest = None
        st.error(str(exc))

latest = st.session_state.latest
if latest:
    visible_request = {"component": component, **inputs}
    if latest.get("request") != visible_request:
        st.warning("The operating inputs changed since this prediction. Predict again before recording the run.")
        latest = None
if latest:
    st.subheader("Prediction")
    a, b, c = st.columns(3)
    a.metric("Predicted component energy", f"{latest['energy_Wh']:.4f} Wh")
    b.metric("Equivalent", f"{latest['energy_kWh']:.6f} kWh")
    c.metric("Guard-adjusted curve points", str(latest["guard_changes"]))
    st.caption(f"{latest['model']} · {latest['status']}")
    st.line_chart({"Elapsed time (s)": [p[0] for p in latest["curve"]], "Cumulative energy (Wh)": [p[1] for p in latest["curve"]]}, x="Elapsed time (s)", y="Cumulative energy (Wh)")
else:
    st.caption("Run a prediction first. A saved prediction is the one linked to the outcome record below.")

st.header("2. Record the measured run outcome")
st.caption("These are observations from the real run, not model predictions.")
with st.form("outcome_form"):
    st.subheader("Production and quality")
    x1, x2, x3 = st.columns(3)
    with x1:
        accepted = st.number_input("Accepted parts", min_value=0, step=1, value=0)
        total = st.number_input("Total parts made", min_value=0, step=1, value=0)
    with x2:
        quality_rule = st.text_input("Quality rule checked", placeholder="e.g. Drawing rev C; Ra <= 1.6 µm")
        quality_status = st.selectbox("Quality result", ["Not recorded", "Pass", "Fail"])
    with x3:
        required_rate = st.number_input("Minimum required output (parts/hour)", min_value=0.0, step=1.0, value=0.0)
        measured_energy = st.number_input("Measured energy at stated boundary (Wh)", min_value=0.0, step=0.1, value=0.0, help="Required for a constrained energy-per-accepted-part comparison.")

    st.subheader("Run and measurement traceability")
    y1, y2, y3 = st.columns(3)
    with y1:
        material = st.text_input("Material and grade")
        tool = st.text_input("Tool ID and wear/state")
        workpiece = st.text_input("Workpiece / part ID")
    with y2:
        coolant = st.text_input("Coolant state")
        machine_state = st.text_input("Machine state")
        boundary = st.text_input("Measurement boundary")
    with y3:
        meter = st.text_input("Meter / sensor ID")
        calibration_date = st.text_input("Calibration date (YYYY-MM-DD)", placeholder="e.g. 2026-01-15")
        run_id = st.text_input("Run / repetition ID")
    record = st.form_submit_button("Record this run", disabled=latest is None)

if record:
    if latest is None:
        st.error("Predict a setting first.")
    elif accepted > total:
        st.error("Accepted parts cannot exceed total parts made.")
    elif not run_id.strip():
        st.error("Enter a run / repetition ID.")
    else:
        outcome = {
            "accepted_parts": int(accepted), "total_parts": int(total),
            "quality_rule": quality_rule.strip(), "quality_status": quality_status.lower() if quality_status != "Not recorded" else "",
            "required_rate": float(required_rate), "boundary_energy_Wh": float(measured_energy) if measured_energy > 0 else None,
        }
        context = {
            "material": material.strip(), "tool": tool.strip(), "workpiece": workpiece.strip(),
            "coolant": coolant.strip(), "machine_state": machine_state.strip(), "boundary": boundary.strip(),
            "meter": meter.strip(), "calibration_date": calibration_date.strip(),
            "run_id": run_id.strip(),
        }
        scenario = dict(latest)
        scenario["outcome"] = outcome
        scenario["context"] = context
        st.session_state.scenarios.append(scenario)
        st.success(f"Recorded run {run_id.strip()}.")

st.header("3. Compare matched runs")
scenarios = st.session_state.scenarios

def qualifies(run):
    o = run.get("outcome", {})
    c = run.get("context", {})
    elapsed = run["inputs"].get("Elapsed_Time_s", 0)
    return bool(
        o.get("accepted_parts", 0) > 0
        and o.get("total_parts", 0) >= o.get("accepted_parts", 0)
        and o.get("quality_rule") and o.get("quality_status") == "pass"
        and o.get("required_rate", 0) > 0
        and o.get("boundary_energy_Wh", 0) > 0
        and elapsed > 0
        and o["accepted_parts"] * 3600 / elapsed >= o["required_rate"]
        and all(c.get(k) for k in ("material", "tool", "workpiece", "coolant", "machine_state", "boundary", "meter", "calibration_date", "run_id"))
    )

def same_context(group):
    checks = [(r["outcome"].get(k) for r in group) for k in ("quality_rule", "required_rate")]
    if any(len(set(values)) != 1 for values in checks):
        return False
    keys = ("material", "tool", "workpiece", "coolant", "machine_state", "boundary", "meter", "calibration_date")
    return all(len({str(r["context"].get(k, "")).lower() for r in group}) == 1 for k in keys)

groups = {}
for run in scenarios:
    o = run.get("outcome", {})
    key = (run["component"], run["inputs"].get("Elapsed_Time_s"), o.get("required_rate"), o.get("quality_rule"))
    groups.setdefault(key, []).append(run)
ranked_groups = []
for group in groups.values():
    if len(group) >= 2 and same_context(group) and all(qualifies(r) for r in group):
        group = sorted(group, key=lambda r: r["outcome"]["boundary_energy_Wh"] / r["outcome"]["accepted_parts"])
        ranked_groups.append(group)
ranked_groups.sort(key=lambda g: g[0]["outcome"]["boundary_energy_Wh"] / g[0]["outcome"]["accepted_parts"])

if ranked_groups:
    group = ranked_groups[0]
    best, highest = group[0], group[-1]
    best_rate = best["outcome"]["boundary_energy_Wh"] / best["outcome"]["accepted_parts"]
    high_rate = highest["outcome"]["boundary_energy_Wh"] / highest["outcome"]["accepted_parts"]
    saving = (1 - best_rate / high_rate) * 100 if high_rate else 0
    st.success(f"Lowest measured energy per accepted part: {best_rate:.4f} Wh/part among {len(group)} matched runs that passed the recorded quality rule and met the output target. {saving:.1f}% below the highest qualifying alternative. Validate on further runs before adopting a setting.")
else:
    st.info("No constrained ranking yet. Record at least two matched runs with measured energy, accepted parts, a passing quality result, a named quality rule, and complete matching run/measurement context.")

st.caption("A constrained ranking is based on the measurements you enter. It does not predict quality or guarantee a future production result. Component model energy is not whole-machine energy.")
if scenarios:
    rows = []
    for i, run in enumerate(scenarios, 1):
        o = run.get("outcome", {})
        elapsed = run["inputs"].get("Elapsed_Time_s", 0)
        accepted_count = o.get("accepted_parts")
        rows.append({
            "Run": o.get("run_id", f"Run {i}"), "Component": run["component"],
            "Elapsed (s)": elapsed, "Settings": ", ".join(f"{k.replace('_',' ')}={v:g}" for k,v in run["inputs"].items() if k != "Elapsed_Time_s"),
            "Predicted component energy (Wh)": run["energy_Wh"], "Quality": o.get("quality_status", ""),
            "Accepted / total": f"{accepted_count if accepted_count is not None else ''} / {o.get('total_parts','')}",
            "Actual output (parts/h)": accepted_count * 3600 / elapsed if accepted_count is not None and elapsed > 0 else None,
            "Measured energy (Wh)": o.get("boundary_energy_Wh"),
            "Measured Wh / accepted part": o.get("boundary_energy_Wh") / accepted_count if accepted_count and o.get("boundary_energy_Wh") else None,
            "Material": run.get("context", {}).get("material", ""), "Tool": run.get("context", {}).get("tool", ""),
            "Workpiece": run.get("context", {}).get("workpiece", ""), "Coolant": run.get("context", {}).get("coolant", ""),
            "Machine state": run.get("context", {}).get("machine_state", ""),
            "Measurement boundary": run.get("context", {}).get("boundary", ""),
            "Meter / sensor": run.get("context", {}).get("meter", ""),
            "Calibration date": run.get("context", {}).get("calibration_date", ""),
        })
    st.dataframe(rows, width="stretch", hide_index=True)
    export_results = []
    for run in scenarios:
        item = dss.predict(run["request"])
        item["outcome"] = run.get("outcome", {})
        item["context"] = run.get("context", {})
        export_results.append(item)
    book = BytesIO()
    export_xlsx(export_results, book)
    st.download_button("Download run records and prediction curves", data=book.getvalue(), file_name="DSS_run_records.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if st.button("Clear session records"):
        st.session_state.scenarios = []
        st.rerun()

with st.expander("Model and study limits"):
    st.markdown("""
- X-axis uses a time-only Linear Regression, Z-axis uses Ridge Regression, and spindle uses K-Nearest Neighbors. The models estimate cumulative integrated component-labelled energy in Wh.
- The studies do not establish that each component-labelled response isolates one motor or represents whole-machine energy. Do not treat model energy as machine-wide consumption.
- No quality, accepted-output, throughput, or tool-wear targets were included in model training. The app records your measured results; it does not predict them.
- Validation is retrospective on the original study machine, not independent industrial validation. No calibrated prediction intervals are included.
- Input ranges are marginal ranges. Confirm that the exact joint combination was studied. X-axis predictions are not affected by speed or feed.
- The measurement boundary, sensor setup, calibration evidence, and some setting units remain unresolved in the source records. Completing the log fields does not itself establish measurement traceability.
""")
