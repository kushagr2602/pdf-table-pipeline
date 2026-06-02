"""Orchestrate extract → clean → validate → deduplicate → write."""

from pathlib import Path
import pandas as pd
from rich.console import Console
from rich.table import Table as RichTable

from config import PipelineConfig
from extractor import extract_tables, RawTable
from cleaner import clean
from validator import validate
from deduplicator import deduplicate

console = Console()


def _output_path(output_dir: Path, source_file: str, page: int, tbl_idx: int) -> Path:
    stem = Path(source_file).stem
    return output_dir / f"{stem}_p{page:03d}_t{tbl_idx}.csv"


def run(pdf_paths: list[str | Path], cfg: PipelineConfig) -> dict:
    output_dir = Path(cfg.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    all_flags: list[pd.DataFrame] = []
    summary_rows: list[dict] = []

    for pdf_path in pdf_paths:
        pdf_path = Path(pdf_path)
        console.rule(f"[bold cyan]{pdf_path.name}")

        raw_tables = extract_tables(pdf_path, cfg.extraction)
        console.print(f"  Extracted [bold]{len(raw_tables)}[/bold] raw table(s)")

        for rt in raw_tables:
            label = f"{rt.source_file} p{rt.page_number} t{rt.table_index}"

            # --- clean ---
            cleaned = clean(rt.data, cfg.cleaning)

            # --- validate ---
            source_meta = {
                "source_file": rt.source_file,
                "page": rt.page_number,
                "table_index": rt.table_index,
            }
            valid_df, flags_df = validate(cleaned, cfg.validation, source_meta)
            all_flags.append(flags_df)

            # --- deduplicate ---
            final_df, dropped_df = deduplicate(valid_df, cfg.deduplication)

            # --- write output ---
            out_path = _output_path(output_dir, rt.source_file, rt.page_number, rt.table_index)
            final_df.to_csv(out_path, index=False)

            row_summary = {
                "source": label,
                "strategy": rt.strategy_used,
                "raw_rows": len(rt.data),
                "after_clean": len(cleaned),
                "flagged": len(flags_df),
                "duplicates_removed": len(dropped_df),
                "final_rows": len(final_df),
                "output": str(out_path),
            }
            summary_rows.append(row_summary)

            status = "[green]OK[/green]" if len(flags_df) == 0 else f"[yellow]{len(flags_df)} flags[/yellow]"
            console.print(f"  {label}: {len(rt.data)}→{len(final_df)} rows  {status}")

    # --- write consolidated flags ---
    if all_flags:
        flags_combined = pd.concat(all_flags, ignore_index=True)
        flag_path = output_dir / cfg.flag_file
        flags_combined.to_csv(flag_path, index=False)
        console.print(f"\n[bold]Quality flags written to:[/bold] {flag_path}  ({len(flags_combined)} total)")
    else:
        flags_combined = pd.DataFrame()

    _print_summary(summary_rows)

    return {
        "summary": pd.DataFrame(summary_rows),
        "flags": flags_combined,
    }


def _print_summary(rows: list[dict]):
    if not rows:
        return
    t = RichTable(title="Pipeline Summary", show_lines=True)
    for col in ["source", "raw_rows", "after_clean", "flagged", "duplicates_removed", "final_rows", "output"]:
        t.add_column(col, overflow="fold")
    for r in rows:
        flagged_str = str(r["flagged"])
        if r["flagged"] > 0:
            flagged_str = f"[yellow]{flagged_str}[/yellow]"
        t.add_row(
            r["source"], str(r["raw_rows"]), str(r["after_clean"]),
            flagged_str, str(r["duplicates_removed"]), str(r["final_rows"]),
            r["output"],
        )
    console.print(t)
