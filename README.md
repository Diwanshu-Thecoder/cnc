# CNC Energy Decision Support

Research prototype for predicting energy on the study machine and recording measured production outcomes.

## Deploy free with Streamlit Community Cloud

1. Use the public repository you created and upload the contents of this folder, including the `models/` directory.
2. Sign in at [share.streamlit.io](https://share.streamlit.io/) with the GitHub account that owns the repository.
3. Choose **Create app**, select the repository and branch, and set the app file path to `streamlit_app.py`.
4. The app will be public by default because its GitHub repository is public. The app code and model artifacts will be visible to everyone. Do not enter confidential production data.

Streamlit Community Cloud is free. Apps without visits for 12 hours go to sleep, so the first visit after a quiet period may take longer while the app wakes up. See the Streamlit deployment and sharing docs for current details.

## Run locally

```bash
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

## What it does

- Loads the three trained research estimators: time-only Linear Regression for X-axis, Ridge Regression for Z-axis, and K-Nearest Neighbors for spindle.
- Predicts cumulative component-labelled energy in Wh for an entered operating scenario.
- Records actual accepted/total parts, a named quality rule and its pass/fail result, required output rate, measured energy at the entered boundary, and measurement/run context.
- Ranks only matched recorded runs by measured Wh per accepted part when quality and throughput requirements are met and traceability fields match.
- Exports run records and predicted energy curves to Excel.

The production and quality values are manually entered measurements. The models do not predict quality or throughput. The study does not establish that component-labelled energy is whole-machine energy. No independent industrial validation or calibrated prediction intervals are included. Check `Model and study limits` in the app before using results.

Session records are held in Streamlit session memory; download the workbook to retain them. This app has no machine connection and does not send machine commands.
