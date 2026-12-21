"""Step 0: print every table, its columns, 3 sample rows and null counts. Paste this output to Claude to finalise column names."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "pipeline"))
from clean import load_all
for name, df in load_all(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")).items():
    print(f"\n=== {name}  rows={len(df)}\ncolumns: {list(df.columns)}\n{df.head(3).to_string()}\nnulls: {df.isna().sum()[df.isna().sum()>0].to_dict()}")
