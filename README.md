# Zippto Night Owl: are late-night orders making or losing money?

Solo Round 2 submission, Data Analyst (Gen AI).

## What it does
- Cleans ~300k raw orders (duplicates, UTC to IST, status/city mess).
- Answers all 12 business questions in SQL (DuckDB). Query and answer are stored together.
- Streamlit dashboard: filters (city, hour band, week, experiment group), KPIs, drill-down city to store to hour, unit economics, full experiment readout (randomisation, conversion, frequency, AOV, margin, novelty), keep-or-kill simulator, 4-week forecast, Ask Zippto (AI), data-quality log.
- Gen AI, with guardrails:
  - **Ask Zippto**: English to read-only SQL (regex guard + DuckDB external access off).
  - **CFO memo**: numbers come from SQL; the LLM may reword, a checker rejects any new number.
  - **Experiment**: lift, 95% CI, p-value, sample-ratio check, and "does it pay" margin check.

## Run
```bash
pip install -r requirements.txt
# put the 8 dataset files in data/raw/
make inspect      # see tables and columns
make all          # clean -> answers -> REPORT.md
make test         # planted-truth tests
make app          # dashboard
```
Set AI keys in `.streamlit/secrets.toml` (see the `.example` file). Without a key the app still works.

## Repo map
- `pipeline/clean.py` cleaning + every assumption (printed in dq_log.json)
- `sql/answers.sql` the 12 queries
- `pipeline/run_answers.py` runs the SQL, adds experiment stats and sensitivity table
- `pipeline/stats.py` experiment maths and simulator
- `pipeline/memo.py`, `pipeline/build_report.py` memo and report from the same numbers
- `app.py` dashboard
- `tests/` synthetic data with planted answers (duplicates, UTC rows, store-night cost)

## Next steps
Store-night schedule optimiser, longer holdout for habit value, day-order spillover from the experiment.
Watch Demo Walkthrough Video https://drive.google.com/file/d/1IFEZfN_7FpN6WKbvmZKDAL2DdAvyQJO3/view?usp=drive_link
