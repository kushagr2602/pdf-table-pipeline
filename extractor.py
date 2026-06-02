"""Extract raw tables from a PDF using multiple layout strategies."""

import pdfplumber
import pandas as pd
from dataclasses import dataclass
from pathlib import Path

from config import ExtractionConfig


@dataclass
class RawTable:
    source_file: str
    page_number: int
    table_index: int
    strategy_used: str
    data: pd.DataFrame


def _is_viable(df: pd.DataFrame, cfg: ExtractionConfig) -> bool:
    return df.shape[0] >= cfg.min_rows and df.shape[1] >= cfg.min_cols


def _extract_with_strategy(page, settings: dict, cfg: ExtractionConfig) -> list[pd.DataFrame]:
    tables = page.extract_tables(table_settings=settings)
    results = []
    for tbl in (tables or []):
        if not tbl or not tbl[0]:
            continue
        df = pd.DataFrame(tbl[1:], columns=tbl[cfg.extraction_header_row] if hasattr(cfg, "extraction_header_row") else tbl[0])
        if _is_viable(df, cfg):
            results.append(df)
    return results


def extract_tables(pdf_path: str | Path, cfg: ExtractionConfig) -> list[RawTable]:
    pdf_path = Path(pdf_path)
    raw_tables: list[RawTable] = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            found: list[tuple[str, pd.DataFrame]] = []

            for settings in cfg.table_settings:
                strategy_name = f"{settings['vertical_strategy']}+{settings['horizontal_strategy']}"
                tables = page.extract_tables(table_settings=settings)
                if not tables:
                    continue
                for tbl in tables:
                    if not tbl or len(tbl) < cfg.min_rows:
                        continue
                    header = tbl[cfg.header_row]
                    rows = [r for i, r in enumerate(tbl) if i != cfg.header_row]
                    df = pd.DataFrame(rows, columns=header)
                    if _is_viable(df, cfg):
                        found.append((strategy_name, df))
                if found:
                    break  # stop trying strategies once we get tables

            for tbl_idx, (strategy, df) in enumerate(found):
                raw_tables.append(RawTable(
                    source_file=pdf_path.name,
                    page_number=page_num,
                    table_index=tbl_idx,
                    strategy_used=strategy,
                    data=df,
                ))

    return raw_tables
