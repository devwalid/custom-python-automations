from typer import Typer, Option
from rich import print
from cpa.automations.file_organizer import organize
from cpa.automations.invoice_extractor import extract_invoices
from cpa.automations.web_monitor import check_once
from cpa.automations.report_builder import _build_report

app = Typer(help="Custom Python Automation (CPA)")

@app.command()
def files(
    src: str,
    dest: str,
    by_date: bool = Option(True, help="Organize by captured date"),
    by_type: bool = Option(True, help="Organize by MIME/extension"),
    dry_run: bool = Option(False, help="Preview only"),
):
    moved = organize(src, dest, by_date=by_date, by_type=by_type, dry_run=dry_run)
    print(f"[green]Done.[/green] Moved {moved} items.")

@app.command()
def invoice(
    inp: str,
    out_summary: str = "out/invoices_summary.csv",
    out_items: str = "out/invoices_items.csv",
    raw_text: bool = Option(False, help="Include truncated raw text in summary CSV"),
):
    n_inv, n_items = extract_invoices(inp, out_summary, out_items, include_raw_text=raw_text)
    print(f"[green]Parsed {n_inv} invoice(s) and {n_items} line item(s).[/green]")
    print(f"[blue]Summary:[/blue] {out_summary}")
    print(f"[blue]Items  :[/blue] {out_items}")

@app.command()
def monitor(
    url: str,
    selector: str = Option("", help="CSS selector (optional)"),
    last_hash_path: str = Option(".monitor_hash", help="File storing last hash"),
):
    changed = check_once(url, selector, last_hash_path)
    print("[yellow]Changed![/yellow]" if changed else "[blue]No change.[/blue]")

@app.command()
def report(
    input_glob: str,
    out_xlsx: str = "summary.xlsx",
):
    _build_report(input_glob, out_xlsx)
    print(f"[green]Report saved to {out_xlsx}[/green]")

if __name__ == "__main__":
    app()