"""Clean and normalize raw extracted DataFrames."""

import re
import pandas as pd
import numpy as np

from config import CleaningConfig


def _normalize_header(name: str | None) -> str:
    if not name:
        return "unnamed"
    name = str(name).strip().lower()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", "_", name)
    return name or "unnamed"


def _dedupe_headers(headers: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            result.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 0
            result.append(h)
    return result


def _coerce_numeric(series: pd.Series) -> pd.Series:
    """Try to cast a column to numeric; return original if not possible."""
    cleaned = series.astype(str).str.replace(r"[$,€£%\s]", "", regex=True)
    converted = pd.to_numeric(cleaned, errors="coerce")
    # only commit if >60% of non-null values converted successfully
    non_null = series.notna().sum()
    if non_null == 0:
        return series
    success_rate = converted.notna().sum() / non_null
    return converted if success_rate >= 0.6 else series


def clean(df: pd.DataFrame, cfg: CleaningConfig) -> pd.DataFrame:
    df = df.copy()

    if cfg.strip_whitespace:
        df = df.map(lambda x: x.strip() if isinstance(x, str) else x)

    # replace empty strings with NaN
    df.replace("", np.nan, inplace=True)

    if cfg.normalize_headers:
        df.columns = _dedupe_headers([_normalize_header(c) for c in df.columns])

    if cfg.drop_empty_rows:
        df.dropna(how="all", inplace=True)

    if cfg.drop_empty_cols:
        df.dropna(axis=1, how="all", inplace=True)

    if cfg.fill_merged_cells and len(df.columns) > 0:
        first_col = df.columns[0]
        df[first_col] = df[first_col].ffill()

    if cfg.coerce_numeric:
        for col in df.columns:
            df[col] = _coerce_numeric(df[col])

    df.reset_index(drop=True, inplace=True)
    return df
