"""Generate the own test set: invoices with line items, rendered from known data.

Each invoice is built in Python first (all arithmetic in Decimal), then rendered to a
PDF. Some are turned into "photos" (rotated, blurred, compressed JPG). The ground
truth is the data the invoice was rendered from, so it is correct by construction
and, unlike FATURA, its amounts add up.

Variety on purpose: 3 layouts (one prints no subtotal), 4 currencies plus none,
European number format, several date formats, discounts, tax rates, fractional
quantities, missing due date / buyer address, and one 2-page invoice.

Usage: uv run python -m eval.own_set <output dir>   (writes files/ and ground_truth/)
"""

import io
import random
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from pathlib import Path

import pymupdf
from PIL import Image, ImageEnhance, ImageFilter

from schema import Invoice, LineItem, Party

COUNT = 20
SEED = 2024
MULTI_PAGE = 7  # index of the invoice with enough rows for two pages
PHOTOS = range(14, 20)  # indexes saved as photo-like JPGs instead of PDFs
CENT = Decimal("0.01")

# shortcut: Windows Arial for the euro/pound glyphs; on other systems MuPDF's default
# font is used and those symbols do not render. Add a bundled font if that matters.
FONT_DIR = Path("C:/Windows/Fonts")

SUPPLIERS = [
    ("Nile Office Supplies Ltd", "14 Gamhuria Street, Khartoum, Sudan"),
    ("Brightline Consulting GmbH", "Lindenstrasse 22, 10969 Berlin, Germany"),
    ("Harbour & Finch Stationers", "3 Quay Lane, Bristol BS1 4QA, United Kingdom"),
    ("Cedar Ridge Software Inc.", "880 Market Street, Suite 400, San Francisco, CA 94102, USA"),
    ("Al-Amal Trading Co.", "Block 9, Industrial Area, Port Sudan, Sudan"),
]
BUYERS = [
    ("Sara Osman", "22 Africa Road, Omdurman, Sudan"),
    ("Kestrel Logistics BV", "Havenweg 5, 3011 Rotterdam, Netherlands"),
    ("Thomas Whitaker", "41 Elm Grove, Leeds LS6 2AB, United Kingdom"),
    ("Greenfield Clinic", "1200 Oak Avenue, Austin, TX 78701, USA"),
    ("Blue Nile Hotel", "Nile Street, Khartoum, Sudan"),
]
ITEMS = [  # description, low price, high price, fractional quantity allowed
    ("A4 copy paper, 500 sheets", 4, 9, False),
    ("Ballpoint pens, box of 50", 6, 15, False),
    ("Consulting, senior engineer (hours)", 80, 150, True),
    ("Laptop stand, aluminium", 25, 60, False),
    ("Printer toner cartridge, black", 40, 95, False),
    ("Website maintenance (hours)", 30, 70, True),
    ("USB-C cable, 2 m", 5, 14, False),
    ("Office chair, ergonomic", 120, 340, False),
    ("Cloud hosting, monthly plan", 20, 200, False),
    ("Delivery charge", 5, 25, False),
    ("Whiteboard markers, set of 8", 4, 11, False),
    ("Training workshop (days)", 400, 900, True),
]
# code, how amounts are printed, price multiplier
CURRENCIES = [
    ("EUR", lambda s: f"{s} €", 1),
    ("GBP", lambda s: f"£{s}", 1),
    ("USD", lambda s: f"USD {s}", 1),
    ("SDG", lambda s: f"SDG {s}", 600),
    (None, lambda s: s, 1),
]
DATE_FORMATS = ["%d %B %Y", "%Y-%m-%d", "%b %d, %Y"]
NUMBER_FORMATS = ["INV-{y}-{n:04d}", "A/{n}", "{y}/{n:03d}", "{n:06d}"]
TAX_RATES = [Decimal(r) for r in ("0", "5", "10", "15", "17", "20")]


def _money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def make_invoice(i: int, rng: random.Random) -> tuple[Invoice, dict]:
    """Build invoice number i and the style needed to print it."""
    layout = i % 3  # 0 classic, 1 modern, 2 simple (prints no subtotal, tax or discount)
    code, fmt_cur, mult = CURRENCIES[i % len(CURRENCIES)]
    european = code == "EUR"

    lines = []
    for _ in range(32 if i == MULTI_PAGE else rng.randint(1, 8)):
        desc, lo, hi, frac = rng.choice(ITEMS)
        qty = Decimal(rng.choice(["0.5", "1.5", "2.5", "4", "7.5"])) if frac else Decimal(rng.randint(1, 12))
        price = _money(Decimal(rng.uniform(lo, hi) * mult))
        lines.append(LineItem(description=desc, quantity=qty, unit_price=price, line_total=_money(qty * price)))

    subtotal = sum((li.line_total for li in lines), Decimal("0"))
    discount_pct = Decimal(rng.choice([5, 10])) if layout != 2 and i % 4 == 1 else None
    discount = _money(subtotal * discount_pct / 100) if discount_pct else None
    tax_rate = rng.choice(TAX_RATES) if layout != 2 else Decimal("0")
    tax = _money((subtotal - (discount or 0)) * tax_rate / 100) if tax_rate else None
    total = subtotal - (discount or 0) + (tax or 0)

    issued = date(2023, 1, 1) + timedelta(days=rng.randint(0, 700))
    sup, buy = SUPPLIERS[i % len(SUPPLIERS)], BUYERS[(i * 2) % len(BUYERS)]
    inv = Invoice(
        supplier=Party(name=sup[0], address=sup[1]),
        buyer=Party(name=buy[0], address=buy[1] if i % 5 != 4 else None),
        invoice_number=NUMBER_FORMATS[i % len(NUMBER_FORMATS)].format(y=issued.year, n=rng.randint(1, 9999)),
        invoice_date=issued,
        due_date=issued + timedelta(days=rng.choice([14, 30, 60])) if i % 3 != 2 else None,
        currency=code,
        line_items=lines,
        subtotal=subtotal if layout != 2 else None,  # not printed on the simple layout
        discount=discount,
        tax=tax,
        total=total,
    )

    def amount(x: Decimal) -> str:
        s = f"{x:,.2f}"
        if european:
            s = s.replace(",", "_").replace(".", ",").replace("_", ".")
        return fmt_cur(s)

    def qty(q: Decimal) -> str:
        s = f"{q.normalize():f}"
        return s.replace(".", ",") if european else s

    style = {
        "layout": layout,
        "amount": amount,
        "qty": qty,
        "date": lambda d: d.strftime(DATE_FORMATS[i % len(DATE_FORMATS)]),
        "tax_rate": tax_rate,
        "discount_pct": discount_pct,
    }
    return inv, style


def render_html(inv: Invoice, s: dict) -> str:
    """HTML for one invoice in one of three layouts."""
    a, e = s["amount"], escape
    meta = [("Invoice No.", e(inv.invoice_number)), ("Date", s["date"](inv.invoice_date))]
    if inv.due_date:
        meta.append(("Due date", s["date"](inv.due_date)))
    buyer = e(inv.buyer.name) + (f"<br>{e(inv.buyer.address)}" if inv.buyer.address else "")
    rows = "".join(
        f"<tr><td>{n}</td><td>{e(li.description)}</td><td class=r>{s['qty'](li.quantity)}</td>"
        f"<td class=r>{a(li.unit_price)}</td><td class=r>{a(li.line_total)}</td></tr>"
        for n, li in enumerate(inv.line_items, 1)
    )
    sums = []
    if inv.subtotal is not None:
        sums.append(("Subtotal", a(inv.subtotal)))
    if inv.discount:
        sums.append((f"Discount ({s['discount_pct']}%)", "-" + a(inv.discount)))
    if inv.tax:
        sums.append((f"VAT {s['tax_rate']}%" if s["layout"] == 0 else f"Tax ({s['tax_rate']}%)", a(inv.tax)))
    sums.append(("<b>Total</b>" if s["layout"] != 1 else "<b>Amount due</b>", f"<b>{a(inv.total)}</b>"))
    sums_html = "".join(f"<tr><td class=r>{k}</td><td class=r>{v}</td></tr>" for k, v in sums)
    meta_html = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in meta)
    head = "<tr><th>#</th><th>Description</th><th class=r>Qty</th><th class=r>Unit price</th><th class=r>Amount</th></tr>"
    sup = f"<b>{e(inv.supplier.name)}</b><br>{e(inv.supplier.address)}"

    if s["layout"] == 0:
        top = (f"<h1>INVOICE</h1><table class=w><tr><td style='width:55%'>{sup}</td>"
               f"<td style='width:45%'><table>{meta_html}</table></td></tr></table>"
               f"<p><b>Bill to:</b><br>{buyer}</p>")
    elif s["layout"] == 1:
        top = (f"<h2>{e(inv.supplier.name)}</h2><p>{e(inv.supplier.address)}</p><table>{meta_html}</table>"
               f"<p><b>Billed to</b><br>{buyer}</p>")
    else:
        top = f"<p>{sup}</p><h2>Invoice</h2><table>{meta_html}</table><p>Customer: {buyer}</p>"
    return (f"{top}<table class='w items'>{head}{rows}</table>"
            f"<table class=sums>{sums_html}</table><p class=small>Thank you for your business.</p>")


CSS = """
@font-face {font-family: inv; src: url(arial.ttf)}
@font-face {font-family: inv; src: url(arialbd.ttf); font-weight: bold}
body {font-family: inv, sans-serif; font-size: 10pt}
table.w {width: 100%} .items th {border-bottom: 1px solid black; text-align: left}
.items td {border-bottom: 1px solid #ccc; padding: 2px} .r {text-align: right}
.sums {margin-top: 10px; margin-left: 300px} .small {font-size: 8pt; color: #555}
"""


def write_pdf(html: str, path: Path) -> None:
    """Render HTML to a PDF, adding A4 pages until all content is placed.

    Note: MuPDF writes a wrong text layer for symbols such as euro and pound; the page
    image is right, and ingestion renders PDFs to images, so this does not matter.
    """
    archive = pymupdf.Archive(str(FONT_DIR)) if FONT_DIR.exists() else None
    story = pymupdf.Story(html, user_css=CSS, archive=archive)
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    page = pymupdf.paper_rect("a4")
    more = True
    while more:
        dev = writer.begin_page(page)
        more, _ = story.place(page + (50, 50, -50, -50))
        story.draw(dev)
        writer.end_page()
    writer.close()
    doc = pymupdf.open("pdf", buf.getvalue())
    doc.subset_fonts()  # embed only the glyphs used: about 2 MB -> tens of KB
    doc.ez_save(str(path))
    doc.close()


def pdf_to_photo(pdf: Path, jpg: Path, rng: random.Random) -> None:
    """Turn a one-page PDF into a photo-like JPG: tilted, blurred, darker, compressed."""
    pix = pymupdf.open(pdf)[0].get_pixmap(dpi=130)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    img = img.rotate(rng.uniform(-2.5, 2.5), expand=True, fillcolor=(205, 200, 190), resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 0.9)))
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.85, 0.95))
    img.save(jpg, quality=55)


def main(out: Path) -> None:
    """Write files/own_XX.(pdf|jpg) and ground_truth/own_XX.json for all invoices."""
    files, gt = out / "files", out / "ground_truth"
    files.mkdir(parents=True, exist_ok=True)
    gt.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    for i in range(COUNT):
        inv, style = make_invoice(i, rng)
        stem = f"own_{i:02d}"
        pdf = files / f"{stem}.pdf"
        write_pdf(render_html(inv, style), pdf)
        if i in PHOTOS:
            pdf_to_photo(pdf, files / f"{stem}.jpg", rng)
            pdf.unlink()
        (gt / f"{stem}.json").write_text(inv.model_dump_json(indent=2), encoding="utf-8")
    print(f"wrote {COUNT} invoices to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
