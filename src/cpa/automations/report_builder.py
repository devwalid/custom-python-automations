from pathlib import Path
import pandas as pd
from cpa.core.logger import get_logger

log = get_logger("cpa.report")

def _build_report(input_glob: str, out_xlsx: str):
    files = list(Path(".").glob(input_glob))
    if not files:
        raise FileNotFoundError(f"No files match {input_glob}")
    dfs = [pd.read_csv(f) for f in files]
    df = pd.concat(dfs, ignore_index=True)


    summary = {
        "rows_total": len(df),
        "cols_total": df.shape[1],
    }
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as xw:
        df.to_excel(xw, index=False, sheet_name="Raw")
        pd.DataFrame([summary]).to_excel(xw, index=False, sheet_name="Summary")
    log.info(f"Report -> {out_xlsx}")