RAW ?= data/raw
inspect:  ; python tools/inspect_raw.py $(RAW)
clean:    ; python pipeline/clean.py $(RAW) data/processed
answers:  ; python pipeline/run_answers.py data/processed
report:   ; python pipeline/build_report.py data/processed
app:      ; streamlit run app.py
test:     ; python -m pytest -q tests
all: clean answers report
