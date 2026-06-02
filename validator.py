"""Validate cleaned DataFrames and emit per-row quality flags."""

import re
import pandas as pd

from config import ValidationConfig


_TYPE_COERCIONS = {
    "int": lambda s: pd.to_numeric(s, errors="coerce").astype("Int64"),
    "float": lambda s: pd.to_numeric(s, errors="coerce"),
    "date": lambda s: pd.to_datetime(s, errors="coerce"),
    "str": lambda s: s.astype(str),
}


def validate(df: pd.DataFrame, cfg: ValidationConfig, source_meta: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns:
        clean_df  — rows that passed all checks (with coerced types applied)
        flags_df  — all flagged rows with columns: row_index, check, detail, + source cols
    """
    flags: list[dict] = []
    meta = source_meta or {}

    def flag(row_idx: int, check: str, detail: str):
        flags.append({"row_index": row_idx, "check": check, "detail": detail, **meta})

    # --- required columns ---
    missing_cols = [c for c in cfg.required_columns if c not in df.columns]
    if missing_cols:
        for i in df.index:
            for c in missing_cols:
                flag(i, "missing_column", f"required column '{c}' absent")

    # --- type coercion ---
    for col, dtype in cfg.column_types.items():
        if col not in df.columns:
            continue
        coerce_fn = _TYPE_COERCIONS.get(dtype)
        if coerce_fn is None:
            continue
        coerced = coerce_fn(df[col])
        bad = df[col].notna() & coerced.isna()
        for i in df.index[bad]:
            flag(i, "type_mismatch", f"col '{col}' value '{df.at[i, col]}' cannot coerce to {dtype}")
        df[col] = coerced

    # --- not-null checks ---
    for col in cfg.not_null_columns:
        if col not in df.columns:
            continue
        null_mask = df[col].isna()
        for i in df.index[null_mask]:
            flag(i, "null_value", f"col '{col}' is null")

    # --- uniqueness checks ---
    for col in cfg.unique_columns:
        if col not in df.columns:
            continue
        dup_mask = df.duplicated(subset=[col], keep=False) & df[col].notna()
        for i in df.index[dup_mask]:
            flag(i, "duplicate_value", f"col '{col}' value '{df.at[i, col]}' is not unique")

    # --- range checks ---
    for col, (lo, hi) in cfg.value_ranges.items():
        if col not in df.columns:
            continue
        numeric = pd.to_numeric(df[col], errors="coerce")
        out_of_range = numeric.notna() & ((numeric < lo) | (numeric > hi))
        for i in df.index[out_of_range]:
            flag(i, "out_of_range", f"col '{col}' value {df.at[i, col]} outside [{lo}, {hi}]")

    # --- regex checks ---
    for col, pattern in cfg.regex_patterns.items():
        if col not in df.columns:
            continue
        regex = re.compile(pattern)
        for i in df.index:
            val = df.at[i, col]
            if pd.notna(val) and not regex.fullmatch(str(val)):
                flag(i, "pattern_mismatch", f"col '{col}' value '{val}' does not match /{pattern}/")

    flagged_indices = {f["row_index"] for f in flags}
    clean_df = df.loc[~df.index.isin(flagged_indices)].copy()
    flags_df = pd.DataFrame(flags) if flags else pd.DataFrame(
        columns=["row_index", "check", "detail"] + list(meta.keys())
    )

    return clean_df, flags_df
