CNC ENERGY DECISION SUPPORT
Research prototype - local use only

START
1. Use Python 3.12 or newer. Model dependencies are pinned in requirements.txt.
2. Open a terminal in this folder and run: python3 -m pip install -r requirements.txt
3. Start the app: python3 app.py --models models
4. Open http://127.0.0.1:8765 in a browser on the same computer.
5. Stop the app with Ctrl+C in the terminal.

WORKFLOW
Choose X-axis, Z-axis, or spindle and enter an operating scenario. Predict energy, then enter the measured result for that run: total and accepted parts, the quality rule checked and its pass/fail result, required output rate, and measured energy at a clearly stated measurement boundary. Add the run and fill in material, tool, workpiece, coolant, machine state, meter/sensor, calibration date, and run ID. Record at least two alternative runs to compare.

A constrained ranking appears only when multiple runs match on component, elapsed time, output target, quality rule, material, tool, workpiece, coolant, machine state, measurement boundary, meter, and calibration date. Every run must have a passing quality result, satisfy the required output rate, and include measured energy and traceability fields. The ranking minimizes measured energy per accepted part. Export run records and model curves to Excel to retain the session data. Records otherwise remain in browser memory and are lost when the page is reloaded or closed.

MODEL AND EVIDENCE
The energy estimators are the selected Step 15 research models: time-only Linear for X-axis, Ridge for Z-axis, and KNN for spindle. The models predict cumulative integrated component-labelled energy in Wh. They do not predict part quality, accepted output, or throughput. The new production, quality, and traceability fields are recorded outcomes, not model inputs.

Reported retrospective same-machine leave-one-condition-out endpoint metrics are: X-axis RMSE 0.640 Wh, MAE 0.538 Wh, R-squared 0.991; Z-axis 0.922 Wh, 0.797 Wh, 0.985; spindle 2.266 Wh, 1.648 Wh, 0.901. This is not independent industrial validation and no calibrated prediction intervals are supplied.

SCOPE AND LIMITS
- The study chapters do not establish that component-labelled energy isolates one motor or equals whole-machine energy. Do not treat model Wh as whole-machine energy. The per-accepted-part comparison requires measured energy at the declared boundary.
- The production ranking is descriptive of run records entered by the user. It does not predict quality, verify sensor readings, or guarantee that a future run will meet the requirements. Validate on additional matched runs before adopting a setting.
- Matching a component and elapsed time does not prove joint experimental coverage. Confirm the exact combination against the recovered experiment design.
- X-axis estimates are time-only; changing speed or feed does not change its model prediction. Nominal time and actual elapsed time are distinct.
- The energy curve uses a nonnegative and nondecreasing guard that may change raw model estimates; the number of changed points is shown.
- The exact measurement boundary, instrument/sensor setup, calibration evidence, and some physical setting units remain unresolved in the source records. Entering these fields in the app does not establish traceability; the user must verify them.
- This local research app has no machine connection and issues no machine commands.

MODEL FILES
The bundled joblib files are executable model artifacts. Use only this package and do not substitute unknown files. The app binds to localhost only.
