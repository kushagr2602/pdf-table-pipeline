"""CLI entry point for the PDF table extraction pipeline."""

import json
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console

from config import (
    PipelineConfig, ExtractionConfig, CleaningConfig,
    ValidationConfig, DeduplicationConfig,
)
from pipeline import run

app = typer.Typer(help="Extract, clean, validate, and deduplicate tables from PDFs.")
console = Console()


@app.command()
def extract(
    pdfs: Annotated[list[Path], typer.Argument(help="One or more PDF files to process")],
    output_dir: Annotated[str, typer.Option("--output", "-o", help="Output directory")] = "output",
    config_file: Annotated[Optional[Path], typer.Option("--config", "-c", help="JSON config file")] = None,
    required_cols: Annotated[Optional[str], typer.Option(help="Comma-separated required column names")] = None,
    not_null: Annotated[Optional[str], typer.Option(help="Comma-separated not-null column names")] = None,
    unique_cols: Annotated[Optional[str], typer.Option(help="Comma-separated unique column names")] = None,
    dedup_strategy: Annotated[str, typer.Option(help="Dedup strategy: exact|subset|fuzzy_key")] = "exact",
    dedup_cols: Annotated[Optional[str], typer.Option(help="Comma-separated subset columns for dedup")] = None,
    min_rows: Annotated[int, typer.Option(help="Minimum rows for a table to be considered valid")] = 2,
    flag_file: Annotated[str, typer.Option(help="Filename for quality flags CSV")] = "quality_flags.csv",
):
    """Extract tables from one or more PDFs and write cleaned CSVs + a quality flags report."""

    # Load base config from file if provided
    if config_file and config_file.exists():
        with open(config_file) as f:
            raw = json.load(f)
        cfg = _cfg_from_dict(raw)
    else:
        cfg = PipelineConfig()

    # CLI args override config file
    cfg.output_dir = output_dir
    cfg.flag_file = flag_file
    cfg.extraction.min_rows = min_rows

    if required_cols:
        cfg.validation.required_columns = [c.strip() for c in required_cols.split(",")]
    if not_null:
        cfg.validation.not_null_columns = [c.strip() for c in not_null.split(",")]
    if unique_cols:
        cfg.validation.unique_columns = [c.strip() for c in unique_cols.split(",")]

    cfg.deduplication.strategy = dedup_strategy
    if dedup_cols:
        cfg.deduplication.subset_cols = [c.strip() for c in dedup_cols.split(",")]

    missing = [str(p) for p in pdfs if not p.exists()]
    if missing:
        console.print(f"[red]Files not found:[/red] {', '.join(missing)}")
        raise typer.Exit(code=1)

    run([str(p) for p in pdfs], cfg)


def _cfg_from_dict(d: dict) -> PipelineConfig:
    return PipelineConfig(
        extraction=ExtractionConfig(**d.get("extraction", {})),
        cleaning=CleaningConfig(**d.get("cleaning", {})),
        validation=ValidationConfig(**d.get("validation", {})),
        deduplication=DeduplicationConfig(**d.get("deduplication", {})),
        output_dir=d.get("output_dir", "output"),
        flag_file=d.get("flag_file", "quality_flags.csv"),
    )


if __name__ == "__main__":
    app()
