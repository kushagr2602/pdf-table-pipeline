from dataclasses import dataclass, field
from typing import Any

@dataclass
class ExtractionConfig:
    # pdfplumber table settings per layout strategy
    table_settings: list[dict] = field(default_factory=lambda: [
        # Strategy 1: explicit lines (most PDFs)
        {
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
            "snap_tolerance": 3,
            "join_tolerance": 3,
        },
        # Strategy 2: text alignment fallback
        {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "snap_tolerance": 5,
            "join_tolerance": 5,
        },
        # Strategy 3: explicit lines with looser snap
        {
            "vertical_strategy": "lines_strict",
            "horizontal_strategy": "lines_strict",
            "snap_tolerance": 8,
            "join_tolerance": 8,
        },
    ])
    min_rows: int = 2          # ignore tables smaller than this
    min_cols: int = 2
    header_row: int = 0        # which row to treat as header


@dataclass
class CleaningConfig:
    strip_whitespace: bool = True
    normalize_headers: bool = True       # lowercase, underscores
    drop_empty_rows: bool = True
    drop_empty_cols: bool = True
    fill_merged_cells: bool = True       # forward-fill blank cells in first col
    coerce_numeric: bool = True          # cast columns that look numeric


@dataclass
class ValidationConfig:
    required_columns: list[str] = field(default_factory=list)
    column_types: dict[str, str] = field(default_factory=dict)  # col -> "int"|"float"|"date"|"str"
    not_null_columns: list[str] = field(default_factory=list)
    unique_columns: list[str] = field(default_factory=list)
    value_ranges: dict[str, tuple[Any, Any]] = field(default_factory=dict)  # col -> (min, max)
    regex_patterns: dict[str, str] = field(default_factory=dict)            # col -> regex


@dataclass
class DeduplicationConfig:
    strategy: str = "exact"   # "exact" | "subset" | "fuzzy_key"
    subset_cols: list[str] = field(default_factory=list)
    keep: str = "first"       # "first" | "last"


@dataclass
class PipelineConfig:
    extraction: ExtractionConfig = field(default_factory=ExtractionConfig)
    cleaning: CleaningConfig = field(default_factory=CleaningConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    deduplication: DeduplicationConfig = field(default_factory=DeduplicationConfig)
    output_dir: str = "output"
    flag_file: str = "quality_flags.csv"
