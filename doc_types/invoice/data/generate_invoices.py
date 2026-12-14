"""
Generate a synthetic, labelled invoice set for the Invoice Extractor eval.

Why synthetic: no client data ever goes in this repo. We control the "right
answer" (ground truth) because we create the document from it.

Output:
  data/invoices/INV-XX.pdf          the documents the extractor sees
  data/ground_truth/INV-XX.json     the correct answers the eval compares to

Run:  python data/generate_invoices.py
Same seed -> same invoices every time, so eval results are comparable.
"""
import json
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

random.seed(42)
ROOT = Path(__file__).parent
PDF_DIR = ROOT / "invoices"
GT_DIR = ROOT / "ground_truth"
PDF_DIR.mkdir(exist_ok=True)
GT_DIR.mkdir(exist_ok=True)

W, H = A4
CENT = Decimal("0.01")


def money(x) -> Decimal:
    return Decimal(str(x)).quantize(CENT, rounding=ROUND_HALF_UP)


# Fictional suppliers (made-up names and VAT numbers).
SUPPLIERS = [
    {"name": "Liffey Office Supplies Ltd", "vat": "IE1234567T", "addr": "14 Quay Street, Dublin 8"},
    {"name": "Wicklow Print & Design", "vat": "IE9876543K", "addr": "Unit 3, Bray Business Park, Co. Wicklow"},
    {"name": "Shannon Cloud Services", "vat": "IE3344556W", "addr": "2 Dock Road, Limerick"},
    {"name": "Corrib Catering Co.", "vat": "IE5566778H", "addr": "9 Mill Lane, Galway"},
    {"name": "Boyne IT Consulting", "vat": "IE7788990P", "addr": "Riverside House, Drogheda, Co. Louth"},
    {"name": "Lee Valley Facilities", "vat": "IE2468135M", "addr": "40 Patrick's Hill, Cork"},
]
BUYER = {"name": "Ardmore Analytics Ltd", "addr": "1 Harbour Square, Dun Laoghaire, Co. Dublin"}

CATALOGUE = {
    "Liffey Office Supplies Ltd": [("A4 copier paper (box of 5 reams)", 24.50), ("Black toner cartridge", 89.00),
                                   ("Ergonomic office chair", 245.00), ("Whiteboard markers (pack of 12)", 11.20),
                                   ("Desk organiser", 18.75)],
    "Wicklow Print & Design": [("Business cards (500)", 65.00), ("A1 poster print", 42.00),
                               ("Brochure design (hours)", 55.00), ("Roll-up banner", 129.00)],
    "Shannon Cloud Services": [("Managed hosting - monthly", 320.00), ("Backup storage 1TB", 45.00),
                               ("Support hours", 85.00), ("SSL certificate renewal", 60.00)],
    "Corrib Catering Co.": [("Working lunch per person", 14.50), ("Tea & coffee service", 3.80),
                            ("Pastry platter", 32.00), ("Delivery charge", 15.00)],
    "Boyne IT Consulting": [("Consulting day rate", 750.00), ("Laptop setup", 95.00),
                            ("Network audit", 1200.00), ("Remote support hours", 70.00)],
    "Lee Valley Facilities": [("Office cleaning - weekly", 180.00), ("Window cleaning", 95.00),
                              ("Waste collection", 60.00), ("Deep carpet clean", 340.00)],
}

# Invoice specs: (layout, supplier index, n_lines, vat_rate or "mixed", special flag)
SPECS = [
    ("classic", 0, 3, 23, None),
    ("classic", 1, 2, 23, None),
    ("classic", 2, 4, 23, None),
    ("classic", 3, 3, 13.5, None),
    ("classic", 4, 2, 23, None),
    ("classic", 5, 3, 23, "scanned"),
    ("modern", 0, 4, 23, None),
    ("modern", 1, 3, 23, None),
    ("modern", 2, 2, 23, None),
    ("modern", 4, 3, 23, "arith_error"),
    ("modern", 5, 2, 23, None),
    ("modern", 3, 4, 13.5, "scanned"),
    ("messy", 0, 3, "mixed", None),
    ("messy", 2, 3, 23, None),
    ("messy", 3, 4, "mixed", None),
    ("messy", 4, 2, 0, "zero_rated"),
    ("messy", 5, 3, 23, "missing_vat_number"),
    ("classic", 1, 14, 23, "long"),
]

DATE_FORMATS = {
    "classic": lambda d: d.strftime("%d/%m/%Y"),
    "modern": lambda d: d.strftime("%d %B %Y"),
    "messy": lambda d: d.strftime("%d.%m.%y"),
}


def build_invoice(i, layout, sup_idx, n_lines, vat, flag):
    sup = SUPPLIERS[sup_idx]
    items = CATALOGUE[sup["name"]]
    inv_date = date(2026, 9, 1) + timedelta(days=random.randint(0, 90))
    due = inv_date + timedelta(days=30)
    prefix = {"classic": "INV-", "modern": "#", "messy": "BR/"}[layout]
    number = f"{prefix}{2026}{random.randint(100, 999)}" if layout != "modern" else f"{random.randint(10000, 99999)}"

    lines = []
    for k in range(n_lines):
        desc, price = items[k % len(items)]
        if n_lines > len(items):
            desc = f"{desc} ({['Sep', 'Oct', 'Nov', 'Dec'][k // len(items)]})"
        qty = random.choice([1, 1, 2, 3, 5, 10]) if price < 200 else random.choice([1, 1, 2])
        rate = vat if vat != "mixed" else random.choice([23, 13.5])
        lines.append({"description": desc, "quantity": qty, "unit_price": money(price),
                      "line_total": money(Decimal(str(price)) * qty), "vat_rate": rate})

    subtotal = sum((l["line_total"] for l in lines), Decimal("0"))
    vat_amount = sum((money(l["line_total"] * Decimal(str(l["vat_rate"])) / 100) for l in lines), Decimal("0"))
    total = subtotal + vat_amount
    printed_total = total + Decimal("10.00") if flag == "arith_error" else total

    inv = {
        "file": f"INV-{i:02d}.pdf",
        "layout": layout,
        "flags": [flag] if flag else [],
        "supplier_name": sup["name"],
        "supplier_vat_number": None if flag == "missing_vat_number" else sup["vat"],
        "invoice_number": number,
        "invoice_date": inv_date.isoformat(),
        "due_date": due.isoformat(),
        "currency": "EUR",
        "line_items": [{k: (float(v) if isinstance(v, Decimal) else v) for k, v in l.items() if k != "vat_rate"}
                       for l in lines],
        "subtotal": float(subtotal),
        "vat_amount": float(vat_amount),
        "total": float(printed_total),
        # What a correct validator should say about this invoice:
        "expected_validation": "fail" if flag in ("arith_error", "missing_vat_number") else "pass",
    }
    return inv, lines


def eur(x):
    return f"€{Decimal(str(x)):,.2f}"


def draw_classic(c, inv, lines, sup):
    c.setFont("Helvetica-Bold", 16); c.drawString(20*mm, H-25*mm, sup["name"])
    c.setFont("Helvetica", 9)
    c.drawString(20*mm, H-31*mm, sup["addr"])
    if inv["supplier_vat_number"]:
        c.drawString(20*mm, H-36*mm, f"VAT No: {inv['supplier_vat_number']}")
    c.setFont("Helvetica-Bold", 20); c.drawRightString(W-20*mm, H-25*mm, "INVOICE")
    c.setFont("Helvetica", 10)
    d = date.fromisoformat
    c.drawRightString(W-20*mm, H-33*mm, f"Invoice No: {inv['invoice_number']}")
    c.drawRightString(W-20*mm, H-38*mm, f"Invoice Date: {DATE_FORMATS['classic'](d(inv['invoice_date']))}")
    c.drawRightString(W-20*mm, H-43*mm, f"Due Date: {DATE_FORMATS['classic'](d(inv['due_date']))}")
    c.drawString(20*mm, H-55*mm, "Bill To:"); c.drawString(20*mm, H-60*mm, BUYER["name"])
    c.drawString(20*mm, H-65*mm, BUYER["addr"])
    y = H-80*mm
    c.setFont("Helvetica-Bold", 10)
    for x, t in [(20, "Description"), (120, "Qty"), (145, "Unit Price"), (175, "Amount")]:
        c.drawString(x*mm, y, t)
    c.line(20*mm, y-2*mm, W-20*mm, y-2*mm)
    c.setFont("Helvetica", 10)
    for l in lines:
        y -= 7*mm
        c.drawString(20*mm, y, l["description"]); c.drawString(120*mm, y, str(l["quantity"]))
        c.drawString(145*mm, y, eur(l["unit_price"])); c.drawString(175*mm, y, eur(l["line_total"]))
    y -= 12*mm
    rate = lines[0]["vat_rate"]
    for label, val in [("Subtotal", inv["subtotal"]), (f"VAT @ {rate}%", inv["vat_amount"]), ("Total", inv["total"])]:
        c.setFont("Helvetica-Bold" if label == "Total" else "Helvetica", 10)
        c.drawString(140*mm, y, label); c.drawRightString(W-20*mm, y, eur(val)); y -= 6*mm
    c.setFont("Helvetica", 8); c.drawString(20*mm, 20*mm, "Payment terms: 30 days. Thank you for your business.")


def draw_modern(c, inv, lines, sup):
    c.setFillColorRGB(0.12, 0.2, 0.35); c.rect(0, H-40*mm, W, 40*mm, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 22); c.drawString(20*mm, H-22*mm, f"INVOICE #{inv['invoice_number']}")
    c.setFont("Helvetica", 10); c.drawString(20*mm, H-30*mm, DATE_FORMATS["modern"](date.fromisoformat(inv["invoice_date"])))
    c.drawRightString(W-20*mm, H-18*mm, sup["name"]); c.drawRightString(W-20*mm, H-24*mm, sup["addr"])
    if inv["supplier_vat_number"]:
        c.drawRightString(W-20*mm, H-30*mm, f"VAT Reg. {inv['supplier_vat_number']}")
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", 9)
    c.drawString(20*mm, H-52*mm, "BILLED TO"); c.setFont("Helvetica-Bold", 10)
    c.drawString(20*mm, H-58*mm, BUYER["name"]); c.setFont("Helvetica", 9); c.drawString(20*mm, H-63*mm, BUYER["addr"])
    c.drawRightString(W-20*mm, H-52*mm, "PAYMENT DUE")
    c.drawRightString(W-20*mm, H-58*mm, DATE_FORMATS["modern"](date.fromisoformat(inv["due_date"])))
    y = H-80*mm
    c.setFillColorRGB(0.93, 0.94, 0.96); c.rect(20*mm, y-3*mm, W-40*mm, 9*mm, fill=1, stroke=0); c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica-Bold", 9)
    for x, t in [(23, "ITEM"), (120, "QTY"), (145, "RATE"), (172, "TOTAL")]:
        c.drawString(x*mm, y, t)
    c.setFont("Helvetica", 10)
    for l in lines:
        y -= 9*mm
        c.drawString(23*mm, y, l["description"]); c.drawString(120*mm, y, str(l["quantity"]))
        c.drawString(145*mm, y, f"{l['unit_price']:,.2f}"); c.drawString(172*mm, y, f"{l['line_total']:,.2f}")
    y -= 14*mm
    for label, val in [("Net", inv["subtotal"]), ("VAT", inv["vat_amount"]), ("AMOUNT DUE (EUR)", inv["total"])]:
        c.setFont("Helvetica-Bold" if "DUE" in label else "Helvetica", 11 if "DUE" in label else 10)
        c.drawString(125*mm, y, label); c.drawRightString(W-20*mm, y, f"{Decimal(str(val)):,.2f}"); y -= 7*mm


def draw_messy(c, inv, lines, sup):
    c.setFont("Courier-Bold", 12); c.drawString(15*mm, H-20*mm, sup["name"].upper())
    c.setFont("Courier", 9); c.drawString(15*mm, H-25*mm, sup["addr"])
    t = c.beginText(15*mm, H-40*mm); t.setFont("Courier", 10)
    t.textLine(f"Bill Ref: {inv['invoice_number']}    Dated {DATE_FORMATS['messy'](date.fromisoformat(inv['invoice_date']))}")
    t.textLine(f"Customer: {BUYER['name']}")
    t.textLine(f"Pay by: {DATE_FORMATS['messy'](date.fromisoformat(inv['due_date']))}")
    t.textLine("")
    t.textLine("Qty x Item                                    @Price    VAT%     Line")
    t.textLine("-" * 74)
    for l in lines:
        t.textLine(f"{l['quantity']:>3} x {l['description'][:38]:<38} {l['unit_price']:>9.2f}  {l['vat_rate']:>5}% {l['line_total']:>9.2f}")
    t.textLine("-" * 74)
    t.textLine(f"{'Total excl. VAT':>58} {inv['subtotal']:>12.2f}")
    if inv["vat_amount"] == 0:
        t.textLine(f"{'VAT (zero-rated)':>58} {0:>12.2f}")
    else:
        t.textLine(f"{'VAT':>58} {inv['vat_amount']:>12.2f}")
    t.textLine(f"{'Grand total EUR':>58} {inv['total']:>12.2f}")
    t.textLine("")
    if inv["supplier_vat_number"]:
        t.textLine(f"Our VAT reg: {inv['supplier_vat_number']}")
    t.textLine("Bank: IBAN IE00 FAKE 0000 0000 0000 00 (synthetic)")
    c.drawText(t)


DRAW = {"classic": draw_classic, "modern": draw_modern, "messy": draw_messy}


def render_pdf(inv, lines, sup, layout) -> bytes:
    buf = BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(inv["file"])
    DRAW[layout](c, inv, lines, sup)
    c.save(); return buf.getvalue()


def to_scanned(pdf_bytes: bytes) -> bytes:
    """Rasterise to an image-only PDF with a slight tilt: no text layer, like a scan."""
    import pypdfium2 as pdfium
    page = pdfium.PdfDocument(pdf_bytes)[0]
    img = page.render(scale=1.4).to_pil().convert("L").rotate(0.8, expand=False, fillcolor=255)
    buf = BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    c.drawImage(ImageReader(img), 0, 0, W, H); c.save(); return buf.getvalue()


def main():
    for i, (layout, s, n, vat, flag) in enumerate(SPECS, start=1):
        inv, lines = build_invoice(i, layout, s, n, vat, flag)
        pdf = render_pdf(inv, lines, SUPPLIERS[s], layout)
        if flag == "scanned":
            pdf = to_scanned(pdf)
        (PDF_DIR / inv["file"]).write_bytes(pdf)
        (GT_DIR / inv["file"].replace(".pdf", ".json")).write_text(json.dumps(inv, indent=2, ensure_ascii=False))
        print(f"{inv['file']}  {layout:<8} {flag or ''}")


if __name__ == "__main__":
    main()
