from __future__ import annotations
import csv, re
from pathlib import Path
from typing import Iterable, Dict, List, Tuple
import pdfplumber
from cpa.core.logger import get_logger

log = get_logger("cpa.invoice")

HEADER_PATTERNS: dict[str, str] = {
    "invoice_no": r"(?:Invoice\s*#|Invoice\s*No\.?|N°\s*Facture)\s*[:#]?\s*([A-Z0-9\-_/]+)",
    "order_id":   r"(?:Order\s*ID|Commande)\s*[:#]?\s*([A-Z0-9\-_/]+)",
    "date":       r"(?:Date|Issued on|Date de facture)\s*[:#]?\s*([\d]{1,2}[\/\-.][\d]{1,2}[\/\-.][\d]{2,4})",
    "customer":   r"(?:Customer|Client|Buyer)\s*[:#]?\s*([^\n]+)",
    "subtotal":   r"(?:Subtotal|Sous-total)\s*[:]?\s*([€$£]?\s?[\d.,]+)",
    "tax":        r"(?:Tax|TVA|VAT)\s*[:]?\s*([€$£]?\s?[\d.,]+)",
    "shipping":   r"(?:Shipping|Livraison)\s*[:]?\s*([€$£]?\s?[\d.,]+)",
    "total":      r"(?:Total\s*(?:Paid)?|Montant\s*Total)\s*[:]?\s*([€$£]?\s?[\d.,]+)",
}

CURRENCY_RE = r"[€$£]?\s?[\d.,]+"

def _extract_text(doc: pdfplumber.PDF) -> str:
    return "/n".join((page.extract_text() or "") for page in doc.pages)

def _find(pattern: str, text: str) -> str:
    m = re.search(pattern, text, flags=re.IGNORECASE)
    return (m.group(1).strip() if m else "")

def _parse_amount(x: str) -> str:
    return x.strip()

def _extract_header_fields(text: str) -> Dict[str, str]:
    row: Dict[str, str] = {}
    for k, pat in HEADER_PATTERNS.items():
        row[k] = _find(pat, text)

    for k in ("subtotal", "tax", "shipping", "total"):
        if row.get(k):
            row[k] = _parse_amount(row[k])
    return row

def _extract_line_items(doc: pdfplumber.PDF) -> List[Dict[str, str]]:
    """
    Heuristic: try tables on the first 2 pages. We look for a table with
    at least 3 columns and header-like cells such as: qty, description, price, total.
    Fallback: try words by y-position to build rows.
    """
    items: List[Dict[str, str]] = []

    for idx, page in enumerate(doc.pages[:2]):
        try:
            tables = page.extract_tables() or []
        except Exception:
            tables = []
        for t in tables:
            if not t or len(t) < 2:
                continue
            header = [c.strip().lower() if c else "" for c in t[0]]
            if len(header) < 3:
                continue

            def col_idx(names: Iterable[str]) -> int | None:
                for i, h in enumerate(header):
                    for n in names:
                        if n in h:
                            return i
                return None
            
            qty_i = col_idx(("qty", "quantity", "qté", "qte", "quantité"))
            name_i = col_idx(("item", "product", "description", "designation"))
            unit_i = col_idx(("unit price", "price", "prix unitaire"))
            total_i = col_idx(("total", "line total", "montant", "amount"))

            if name_i is None or (unit_i is None and total_i is None):
                continue

            for r in t[1]:
                if not any(r):
                    continue
                def safe(i: int | None) -> str:
                    return (r[i] or "").strip() if i is not None and i < len(r) else ""
                item = {
                    "qty": safe(qty_i),
                    "name": safe(name_i),
                    "unit_price": safe(unit_i),
                    "line_total": safe(total_i),
                    "page": str(idx + 1),
                }
                if any(item.values()):
                    items.append(item)

    if items:
        return items

    try:
        page = doc.pages[0]
        words = page.extract_words() or []

        rows: Dict[int, List[Dict[str, str]]] = {}
        for w in words:
            y = int(round(w["top"]))
            rows.setdefault(y, []).append(w)
        for y in sorted(rows):
            textline = " ".join(w["text"] for w in sorted(rows[y], key=lambda z: z["x"]))
            m = re.search(
                rf"^(\d+)\s+(.+?)\s+({CURRENCY_RE})\s+({CURRENCY_RE})$",
                textline
            )
            if m:
                items.append({
                    "qty": m.group(1), "name": m.group(2),
                    "unit_price": m.group(3), "line_total": m.group(4), "page": "1"
                })
    except Exception:
        pass

    return items

def extract_invoices(inp: str, out_summary: str, out_items: str, include_raw_text: bool=False) -> Tuple[int, int]:
    """
    Extract header fields + line items from invoice/receipt PDFs.
    Returns (#invoices, #line_items).
    """
    in_path = Path(inp)
    pdfs: List[Path] = [in_path] if in_path.is_file() else list(in_path.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"No PDFs found at {inp}")
    
    summary_rows: List[Dict[str, str]] = []
    items_rows: List[Dict[str, str]] = []

    for pdf in pdfs:
        with pdfplumber.open(pdf) as doc:
            text = _extract_text(doc)
            header = _extract_header_fields(text)
            header["source_file"] = pdf.name
            if include_raw_text:
                header["raw_text"] = text[:5000]
            summary_rows.append(header)

            items = _extract_line_items(doc)
            for it in items:
                it["source_file"] = pdf.name
                items_rows.append(it)

    Path(out_summary).parent.mkdir(parents=True, exist_ok=True)
    Path(out_items).parent.mkdir(parents=True, exist_ok=True)

    if summary_rows:
        with open(out_summary, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)
    else:
        with open(out_summary, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["source_file"])
            writer.writeheader()

    if items_rows:
        with open(out_items, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(items_rows[0].keys()))
            writer.writeheader()
            writer.writerows(items_rows)

    else:
        with open(out_items, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["source_file"])
            writer.writeheader()

    log.info(f"Invoice parsed: {len(summary_rows)} | Line items: {len(items_rows)}")
    return len(summary_rows), len(items_rows)