"""Deduplicate cleaned DataFrames with configurable strategies."""

import pandas as pd

from config import DeduplicationConfig


def deduplicate(df: pd.DataFrame, cfg: DeduplicationConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns:
        deduped_df   — rows kept after dedup
        dropped_df   — rows removed as duplicates
    """
    if df.empty:
        return df.copy(), pd.DataFrame(columns=df.columns)

    if cfg.strategy == "exact":
        subset = None
        dup_mask = df.duplicated(subset=subset, keep=cfg.keep)

    elif cfg.strategy == "subset":
        cols = [c for c in cfg.subset_cols if c in df.columns]
        if not cols:
            return df.copy(), pd.DataFrame(columns=df.columns)
        dup_mask = df.duplicated(subset=cols, keep=cfg.keep)

    elif cfg.strategy == "fuzzy_key":
        # Normalize key columns (lower + strip) before matching
        cols = [c for c in cfg.subset_cols if c in df.columns]
        if not cols:
            return df.copy(), pd.DataFrame(columns=df.columns)
        key_df = df[cols].apply(
            lambda s: s.astype(str).str.lower().str.strip() if s.dtype == object else s
        )
        dup_mask = key_df.duplicated(keep=cfg.keep)

    else:
        raise ValueError(f"Unknown dedup strategy: {cfg.strategy!r}")

    deduped_df = df[~dup_mask].copy()
    dropped_df = df[dup_mask].copy()
    return deduped_df, dropped_df
