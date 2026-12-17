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


# ---------------------------------------------------------------------------
# HARD SET (INV-19 to INV-28): cases where models are expected to differ.
# Built separately with its own random generator, so the first 18 never change.
# ---------------------------------------------------------------------------
HARD = random.Random(2027)
UK_SUPPLIER = {"name": "Thames Valley Software Ltd", "vat": "GB123456789", "addr": "12 Kings Road, Reading RG1 3AA, UK"}


def _lines(sup_name, n, rate, rng=HARD, extra=None):
    items = CATALOGUE[sup_name]
    out = []
    for k in range(n):
        desc, price = items[k % len(items)]
        if n > len(items):
            desc = f"{desc} (week {k + 1})"
        qty = rng.choice([1, 2, 3, 4]) if price < 200 else 1
        out.append({"description": desc, "quantity": qty, "unit_price": money(price),
                    "line_total": money(Decimal(str(price)) * qty), "vat_rate": rate})
    return out + (extra or [])


def _truth(i, layout, flags, sup, number, inv_date, due, lines, currency="EUR",
           vat_number="default", total_override=None, expected="pass", note=""):
    subtotal = sum((l["line_total"] for l in lines), Decimal("0"))
    vat_amount = sum((money(l["line_total"] * Decimal(str(l["vat_rate"])) / 100) for l in lines), Decimal("0"))
    total = subtotal + vat_amount
    return {
        "file": f"INV-{i:02d}.pdf", "layout": layout, "set": "hard", "flags": flags, "what_makes_it_hard": note,
        "supplier_name": sup["name"],
        "supplier_vat_number": sup["vat"] if vat_number == "default" else vat_number,
        "invoice_number": number, "invoice_date": inv_date.isoformat(),
        "due_date": due.isoformat() if due else None, "currency": currency,
        "line_items": [{"description": l["description"], "quantity": l["quantity"],
                        "unit_price": float(l["unit_price"]), "line_total": float(l["line_total"])} for l in lines],
        "subtotal": float(subtotal), "vat_amount": float(vat_amount),
        "total": float(total_override if total_override is not None else total),
        "expected_validation": expected,
    }


def _eu(x) -> str:
    """European number format: 1.234,56"""
    return f"{Decimal(str(x)):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _table(c, y, lines, fmt=eur, font="Helvetica", size=10, step=7, x=(20, 120, 145, 175)):
    c.setFont(font + "-Bold", size)
    for xx, t in zip(x, ["Description", "Qty", "Unit Price", "Amount"]):
        c.drawString(xx * mm, y, t)
    c.line(20 * mm, y - 2 * mm, W - 20 * mm, y - 2 * mm)
    c.setFont(font, size)
    for l in lines:
        y -= step * mm
        c.drawString(x[0] * mm, y, l["description"]); c.drawString(x[1] * mm, y, str(l["quantity"]))
        c.drawString(x[2] * mm, y, fmt(l["unit_price"])); c.drawString(x[3] * mm, y, fmt(l["line_total"]))
    return y


def _header(c, sup, title, rows, vat_label="VAT No", show_vat=True, size=10):
    c.setFont("Helvetica-Bold", size + 6); c.drawString(20 * mm, H - 25 * mm, sup["name"])
    c.setFont("Helvetica", size - 1); c.drawString(20 * mm, H - 31 * mm, sup["addr"])
    if show_vat:
        c.drawString(20 * mm, H - 36 * mm, f"{vat_label}: {sup['vat']}")
    c.setFont("Helvetica-Bold", size + 10); c.drawRightString(W - 20 * mm, H - 25 * mm, title)
    c.setFont("Helvetica", size)
    for k, r in enumerate(rows):
        c.drawRightString(W - 20 * mm, H - (33 + 5 * k) * mm, r)


def _totals(c, y, rows, fmt=eur, size=10):
    for label, val in rows:
        c.setFont("Helvetica-Bold" if "Total" in label or "TOTAL" in label else "Helvetica", size)
        c.drawString(130 * mm, y, label); c.drawRightString(W - 20 * mm, y, fmt(val) if not isinstance(val, str) else val)
        y -= 6 * mm
    return y


def _pdf(draw) -> bytes:
    buf = BytesIO(); c = canvas.Canvas(buf, pagesize=A4); draw(c); c.save(); return buf.getvalue()


def _photo(pdf_bytes: bytes) -> bytes:
    """Phone-photo look: low resolution, 3 degree tilt, blur, grain, uneven light."""
    import pypdfium2 as pdfium
    from PIL import Image, ImageFilter
    img = pdfium.PdfDocument(pdf_bytes)[0].render(scale=0.9).to_pil().convert("L")
    img = img.rotate(-3, expand=True, fillcolor=200).filter(ImageFilter.GaussianBlur(0.9))
    w, h = img.size
    shade = Image.linear_gradient("L").resize((w, h)).point(lambda v: 255 - v // 4)
    img = Image.composite(img, Image.new("L", (w, h), 150), shade)
    noise = Image.effect_noise((w, h), 18)
    img = Image.blend(img, noise, 0.12)
    buf = BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    c.drawImage(ImageReader(img), 0, 0, W, H); c.save(); return buf.getvalue()


def build_hard():
    """Returns list of (truth, pdf_bytes)."""
    out = []
    S = SUPPLIERS
    d = lambda m, day: date(2026, m, day)

    # 19: phone photo of a classic invoice
    lines = _lines(S[0]["name"], 4, 23)
    t = _truth(19, "photo", ["photo"], S[0], "INV-2026511", d(10, 6), d(11, 5), lines,
               note="Phone photo: tilted, blurred, grainy, uneven light")
    def draw(c):
        _header(c, S[0], "INVOICE", [f"Invoice No: {t['invoice_number']}", "Invoice Date: 06/10/2026", "Due Date: 05/11/2026"])
        y = _table(c, H - 80 * mm, lines) - 12 * mm
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 23%", t["vat_amount"]), ("Total", t["total"])])
    out.append((t, _photo(_pdf(draw))))

    # 20: two pages, 30 lines, totals only on page 2
    lines = _lines(S[5]["name"], 30, 23)
    t = _truth(20, "multipage", ["multipage", "long"], S[5], "INV-2026640", d(11, 2), d(12, 2), lines,
               note="30 lines over 2 pages; totals only on page 2")
    def draw(c):
        _header(c, S[5], "INVOICE", [f"Invoice No: {t['invoice_number']}", "Invoice Date: 02/11/2026", "Due Date: 02/12/2026"])
        _table(c, H - 60 * mm, lines[:24], step=7)
        c.setFont("Helvetica-Oblique", 9); c.drawRightString(W - 20 * mm, 15 * mm, "Continued on page 2 / Page 1 of 2")
        c.showPage()
        c.setFont("Helvetica", 9); c.drawString(20 * mm, H - 15 * mm, f"{S[5]['name']} - Invoice {t['invoice_number']} (continued)")
        y = _table(c, H - 30 * mm, lines[24:]) - 12 * mm
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 23%", t["vat_amount"]), ("Total", t["total"])])
        c.setFont("Helvetica-Oblique", 9); c.drawRightString(W - 20 * mm, 15 * mm, "Page 2 of 2")
    out.append((t, _pdf(draw)))

    # 21: discount line (negative amount)
    base = _lines(S[4]["name"], 3, 23)
    disc_amt = -money(sum(l["line_total"] for l in base) * Decimal("0.10"))
    lines = base + [{"description": "Loyalty discount 10%", "quantity": 1, "unit_price": disc_amt, "line_total": disc_amt, "vat_rate": 23}]
    t = _truth(21, "discount", ["discount"], S[4], "INV-2026702", d(9, 22), d(10, 22), lines,
               note="A negative discount line reduces the subtotal")
    def draw(c):
        _header(c, S[4], "INVOICE", [f"Invoice No: {t['invoice_number']}", "Invoice Date: 22/09/2026", "Due Date: 22/10/2026"])
        y = _table(c, H - 80 * mm, lines) - 12 * mm
        _totals(c, y, [("Subtotal (after discount)", t["subtotal"]), ("VAT @ 23%", t["vat_amount"]), ("Total", t["total"])])
    out.append((t, _pdf(draw)))

    # 22: credit note (all amounts negative)
    pos = _lines(S[1]["name"], 2, 23)
    lines = [{**l, "unit_price": -l["unit_price"], "line_total": -l["line_total"]} for l in pos]
    t = _truth(22, "credit_note", ["credit_note"], S[1], "CN-2026031", d(11, 18), None, lines,
               note="Credit note: negative amounts, no due date, refers to an earlier invoice number")
    def draw(c):
        _header(c, S[1], "CREDIT NOTE", [f"Credit Note No: {t['invoice_number']}", "Date: 18/11/2026",
                                         "Re: Invoice INV-2026877 (returned goods)"])
        y = _table(c, H - 80 * mm, lines) - 12 * mm
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 23%", t["vat_amount"]), ("Total credit", t["total"])])
    out.append((t, _pdf(draw)))

    # 23: UK supplier, GBP, UK VAT 20%
    lines = _lines("Shannon Cloud Services", 3, 20)
    lines = [{**l, "description": l["description"].replace("Managed hosting", "Software licence")} for l in lines]
    t = _truth(23, "foreign", ["gbp", "uk_vat"], UK_SUPPLIER, "TVS-88213", d(10, 15), d(11, 14), lines, currency="GBP",
               note="UK supplier: pounds, 20% VAT, GB VAT number")
    gbp = lambda x: f"£{Decimal(str(x)):,.2f}"
    def draw(c):
        _header(c, UK_SUPPLIER, "INVOICE", [f"Invoice No: {t['invoice_number']}", "Tax point: 15 October 2026",
                                            "Payment due: 14 November 2026"], vat_label="VAT Reg No")
        y = _table(c, H - 80 * mm, lines, fmt=gbp) - 12 * mm
        _totals(c, y, [("Net", t["subtotal"]), ("VAT @ 20%", t["vat_amount"]), ("Total GBP", t["total"])], fmt=gbp)
    out.append((t, _pdf(draw)))

    # 24: balance-due distractor (previous balance and payment received)
    lines = _lines(S[2]["name"], 3, 23)
    t = _truth(24, "statement", ["distractor_totals"], S[2], "INV-2026815", d(11, 1), d(12, 1), lines,
               note="Shows previous balance and balance due; the invoice total is a different number")
    def draw(c):
        _header(c, S[2], "INVOICE", [f"Invoice No: {t['invoice_number']}", "PO Number: PO-55120", "Invoice Date: 01/11/2026",
                                     "Due Date: 01/12/2026"])
        y = _table(c, H - 85 * mm, lines) - 12 * mm
        prev, paid = Decimal("1240.00"), Decimal("-1240.00")
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 23%", t["vat_amount"]), ("Invoice Total", t["total"]),
                       ("Previous balance", prev), ("Payment received", paid),
                       ("BALANCE DUE", Decimal(str(t["total"])) + prev + paid + Decimal("312.40")),
                       ("(includes overdue INV-2026790)", "")])
    out.append((t, _pdf(draw)))

    # 25: ambiguous day/month date (03/04 = 3 April, Irish day-first)
    lines = _lines(S[3]["name"], 3, 13.5)
    t = _truth(25, "ambiguous_date", ["ambiguous_date"], S[3], "INV-2026377", d(4, 3), d(5, 3), lines,
               note="Date 03/04/2026 is 3 April (day first), not 4 March")
    def draw(c):
        _header(c, S[3], "INVOICE", [f"Invoice No: {t['invoice_number']}", "Invoice Date: 03/04/2026", "Due Date: 03/05/2026"])
        y = _table(c, H - 80 * mm, lines) - 12 * mm
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 13.5%", t["vat_amount"]), ("Total", t["total"])])
    out.append((t, _pdf(draw)))

    # 26: both supplier and customer VAT numbers printed, customer's more prominent
    lines = _lines(S[0]["name"], 3, 23)
    t = _truth(26, "two_vat_numbers", ["two_vat_numbers"], S[0], "INV-2026923", d(10, 20), d(11, 19), lines,
               note="Customer's VAT number is printed big at the top; the supplier's is small in the footer")
    def draw(c):
        c.setFont("Helvetica-Bold", 20); c.drawString(20 * mm, H - 25 * mm, "INVOICE")
        c.setFont("Helvetica-Bold", 11); c.drawString(20 * mm, H - 38 * mm, f"Customer: {BUYER['name']}")
        c.drawString(20 * mm, H - 44 * mm, "Customer VAT No: IE9988776Q")
        c.setFont("Helvetica", 10)
        for k, r in enumerate([f"Invoice No: {t['invoice_number']}", "Invoice Date: 20/10/2026", "Due Date: 19/11/2026"]):
            c.drawRightString(W - 20 * mm, H - (33 + 5 * k) * mm, r)
        y = _table(c, H - 70 * mm, lines) - 12 * mm
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 23%", t["vat_amount"]), ("Total", t["total"])])
        c.setFont("Helvetica", 7)
        c.drawString(20 * mm, 18 * mm, f"Issued by {S[0]['name']}, {S[0]['addr']}. VAT No {S[0]['vat']}. Registered in Ireland 554433.")
    out.append((t, _pdf(draw)))

    # 27: tiny, faint print (old fax / thermal look)
    lines = _lines(S[3]["name"], 4, 13.5)
    t = _truth(27, "faint", ["faint", "tiny_font"], S[3], "INV-2026468", d(9, 9), d(10, 9), lines,
               note="6-point grey text, low contrast")
    def draw(c):
        c.setFillColorRGB(0.62, 0.62, 0.62)
        _header(c, S[3], "INVOICE", [f"Invoice No: {t['invoice_number']}", "Invoice Date: 09/09/2026", "Due Date: 09/10/2026"], size=6)
        y = _table(c, H - 60 * mm, lines, size=6, step=4) - 8 * mm
        _totals(c, y, [("Subtotal", t["subtotal"]), ("VAT @ 13.5%", t["vat_amount"]), ("Total", t["total"])], size=6)
    out.append((t, _photo(_pdf(draw)) if False else _pdf(draw)))

    # 28: European number format (1.234,56) and amounts over 1,000
    lines = _lines("Boyne IT Consulting", 4, 23)
    t = _truth(28, "eu_numbers", ["eu_number_format"], S[4], "2026/1187", d(12, 1), d(12, 31), lines,
               note="Numbers written 1.234,56 (dot for thousands, comma for decimals)")
    eu = lambda x: f"€ {_eu(x)}"
    def draw(c):
        _header(c, S[4], "RECHNUNG / INVOICE", [f"Nr.: {t['invoice_number']}", "Datum: 01.12.2026", "Fällig: 31.12.2026"],
                vat_label="USt-IdNr / VAT")
        y = _table(c, H - 80 * mm, lines, fmt=eu) - 12 * mm
        _totals(c, y, [("Netto", t["subtotal"]), ("MwSt 23%", t["vat_amount"]), ("Gesamt / Total", t["total"])], fmt=eu)
    out.append((t, _pdf(draw)))

    return out


def main():
    import sys
    force = "--force" in sys.argv  # re-create files that already exist (changes PDF bytes, so avoid)
    for i, (layout, s, n, vat, flag) in enumerate(SPECS, start=1):
        inv, lines = build_invoice(i, layout, s, n, vat, flag)
        inv["set"] = "core"
        pdf_path = PDF_DIR / inv["file"]
        if force or not pdf_path.exists():
            pdf = render_pdf(inv, lines, SUPPLIERS[s], layout)
            pdf_path.write_bytes(to_scanned(pdf) if flag == "scanned" else pdf)
        (GT_DIR / inv["file"].replace(".pdf", ".json")).write_text(json.dumps(inv, indent=2, ensure_ascii=False))
        print(f"{inv['file']}  {layout:<14} {flag or ''}")
    for truth, pdf in build_hard():
        pdf_path = PDF_DIR / truth["file"]
        if force or not pdf_path.exists():
            pdf_path.write_bytes(pdf)
        (GT_DIR / truth["file"].replace(".pdf", ".json")).write_text(json.dumps(truth, indent=2, ensure_ascii=False))
        print(f"{truth['file']}  {truth['layout']:<14} HARD: {truth['what_makes_it_hard']}")


if __name__ == "__main__":
    main()
