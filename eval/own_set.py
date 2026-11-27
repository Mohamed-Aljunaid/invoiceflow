"""Generate the own test set: invoices with line items, rendered from known data.

Each invoice is built in Python first (all arithmetic in Decimal), then rendered to a
PDF. Some are turned into "photos" (tilted, skewed, unevenly lit, blurred, compressed
JPG). The ground truth is the data the invoice was rendered from, so it is correct by
construction and, unlike FATURA, its amounts add up.

Made hard on purpose, but every answer follows from schema/schema.md:
- distractors next to the real fields: a "Ship to" party (sometimes printed before
  "Bill to"), order numbers, customer IDs, order dates and bank details;
- payment terms without a due date (due_date stays null, it is not calculated);
- "$" alone (currency null) and dates in the supplier's local style (31.01.2024 in
  Berlin, 31/01/2024 in Bristol, 01/31/2024 in San Francisco);
- two tax lines with a printed "Total tax" (tax is that sum);
- three table layouts (reordered columns, an item-code column), long descriptions that
  wrap, European number format, discounts printed as "(12.50)", five fonts;
- two 2-page invoices and 8 photo-like JPGs.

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
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from schema import Invoice, LineItem, Party

COUNT = 20
SEED = 2024
MULTI_PAGE = (7, 12)  # indexes with enough rows for two pages
PHOTOS = (2, 5, 9, 13, 15, 17, 18, 19)  # indexes saved as photo-like JPGs instead of PDFs
CENT = Decimal("0.01")

# shortcut: Windows fonts (Arial, Times, Courier, Georgia, Verdana); on other systems MuPDF's
# default font is used and the euro/pound glyphs do not render. Bundle fonts if that matters.
FONT_DIR = Path("C:/Windows/Fonts")
FONTS = [("arial", "arialbd"), ("times", "timesbd"), ("cour", "courbd"), ("georgia", "georgiab"),
         ("verdana", "verdanab")]

# name, address, currency code (None: only "$" is printed), how amounts are printed,
# price multiplier, date format, European number format
SUPPLIERS = [
    ("Nile Office Supplies Ltd", "14 Gamhuria Street, Khartoum, Sudan",
     "SDG", lambda s: f"SDG {s}", 600, "%d %B %Y", False),
    ("Brightline Consulting GmbH", "Lindenstrasse 22, 10969 Berlin, Germany",
     "EUR", lambda s: f"{s} €", 1, "%d.%m.%Y", True),
    ("Harbour & Finch Stationers", "3 Quay Lane, Bristol BS1 4QA, United Kingdom",
     "GBP", lambda s: f"£{s}", 1, "%d/%m/%Y", False),
    ("Cedar Ridge Software Inc.", "880 Market Street, Suite 400, San Francisco, CA 94102, USA",
     None, lambda s: f"${s}", 1, "%m/%d/%Y", False),
    ("Al-Amal Trading Co.", "Block 9, Industrial Area, Port Sudan, Sudan",
     "USD", lambda s: f"USD {s}", 1, "%Y-%m-%d", False),
]
BUYERS = [
    ("Sara Osman", "22 Africa Road, Omdurman, Sudan"),
    ("Kestrel Logistics BV", "Havenweg 5, 3011 Rotterdam, Netherlands"),
    ("Thomas Whitaker", "41 Elm Grove, Leeds LS6 2AB, United Kingdom"),
    ("Greenfield Clinic", "1200 Oak Avenue, Austin, TX 78701, USA"),
    ("Blue Nile Hotel", "Nile Street, Khartoum, Sudan"),
]
SHIP_TO = [  # distractors: never the buyer
    ("Kestrel Warehouse 3", "Industrieweg 40, 3044 Rotterdam, Netherlands"),
    ("Greenfield Clinic - North Branch", "77 Lamar Blvd, Austin, TX 78756, USA"),
    ("Site office, Tuti Island project", "Tuti Island, Khartoum, Sudan"),
    ("Reception, Blue Nile Hotel Annex", "Street 15, Amarat, Khartoum, Sudan"),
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
    ("Annual software licence renewal - Professional edition, 25 named users, "
     "including priority support and quarterly health checks", 900, 2500, False),
    ("Network cabling, Cat6, installed per point including testing and labelling", 35, 80, False),
]
NUMBER_FORMATS = ["INV-{y}-{n:04d}", "A/{n}", "{y}/{n:03d}", "{n:06d}"]
TAX_RATES = [Decimal(r) for r in ("0", "5", "10", "15", "17", "20")]
LEVY = Decimal("2")  # second tax line on split-tax invoices


def _money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def make_invoice(i: int, rng: random.Random) -> tuple[Invoice, dict]:
    """Build invoice number i and the style needed to print it."""
    layout = i % 3  # 0 classic, 1 modern (item codes), 2 simple (prints no subtotal, tax or discount)
    sup_name, sup_addr, code, fmt_cur, mult, date_fmt, european = SUPPLIERS[i % len(SUPPLIERS)]

    lines = []
    for _ in range(26 if i in MULTI_PAGE else rng.randint(1, 8)):
        desc, lo, hi, frac = rng.choice(ITEMS)
        qty = Decimal(rng.choice(["0.5", "1.5", "2.5", "4", "7.5"])) if frac else Decimal(rng.randint(1, 12))
        price = _money(Decimal(rng.uniform(lo, hi) * mult))
        lines.append(LineItem(description=desc, quantity=qty, unit_price=price, line_total=_money(qty * price)))

    subtotal = sum((li.line_total for li in lines), Decimal("0"))
    discount_pct = Decimal(rng.choice([5, 10])) if layout != 2 and i % 4 == 1 else None
    discount = _money(subtotal * discount_pct / 100) if discount_pct else None
    base = subtotal - (discount or 0)
    tax_parts = []  # (label, amount) as printed
    if layout != 2:
        rate = rng.choice(TAX_RATES)
        if rate:
            tax_parts.append((f"VAT {rate}%" if layout == 0 else f"Sales tax ({rate}%)", _money(base * rate / 100)))
        if i % 4 == 3:
            tax_parts.append((f"Service levy ({LEVY}%)", _money(base * LEVY / 100)))
    tax = sum((amt for _, amt in tax_parts), Decimal("0")) or None
    total = base + (tax or 0)

    issued = date(2023, 1, 1) + timedelta(days=rng.randint(0, 700))
    due_days = rng.choice([14, 30, 60])
    has_due = i % 3 != 2  # the others print only payment terms
    buy = BUYERS[(i * 2) % len(BUYERS)]
    inv = Invoice(
        supplier=Party(name=sup_name, address=sup_addr),
        buyer=Party(name=buy[0], address=buy[1] if i % 5 != 4 else None),
        invoice_number=NUMBER_FORMATS[i % len(NUMBER_FORMATS)].format(y=issued.year, n=rng.randint(1, 9999)),
        invoice_date=issued,
        due_date=issued + timedelta(days=due_days) if has_due else None,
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
        "date": lambda d: d.strftime(date_fmt),
        "tax_parts": tax_parts,
        "discount_pct": discount_pct,
        "terms": f"Net {due_days}" if not has_due or i % 4 == 0 else None,
        "ship_to": SHIP_TO[(i // 2) % len(SHIP_TO)] if i % 2 == 0 else None,
        "order_no": f"SO-{issued.year}-{rng.randint(1000, 9999)}",
        "customer_id": f"C{rng.randint(10000, 99999)}",
        "order_date": issued - timedelta(days=rng.randint(2, 20)) if i % 3 == 0 else None,
        "account": f"{rng.randint(10**11, 10**12 - 1)}",
        "codes": [f"{rng.randint(10, 99)}-{rng.randint(1000, 9999)}" for _ in lines],
        "font": FONTS[(i + i // 5) % len(FONTS)],
    }
    return inv, style


def render_html(inv: Invoice, s: dict) -> str:
    """HTML for one invoice in one of three layouts, with the distractors in `s`."""
    a, e, layout = s["amount"], escape, s["layout"]
    meta = [("Customer ID", s["customer_id"]), ("Order No.", s["order_no"]), ("Invoice No.", e(inv.invoice_number))]
    if s["order_date"]:
        meta.append(("Order date", s["date"](s["order_date"])))
    meta.append(("Invoice date", s["date"](inv.invoice_date)))
    if inv.due_date:
        meta.append(("Due date", s["date"](inv.due_date)))
    if s["terms"]:
        meta.append(("Payment terms", s["terms"]))

    def party(name: str, address: str | None) -> str:
        return e(name) + (f"<br>{e(address)}" if address else "")

    buyer = party(inv.buyer.name, inv.buyer.address)
    ship = party(*s["ship_to"]) if s["ship_to"] else None

    if layout == 0:
        head = ["#", "Description", "Qty", "Unit price", "Amount"]
        cells = lambda n, li, c: [str(n), e(li.description), s["qty"](li.quantity), a(li.unit_price), a(li.line_total)]  # noqa: E731
    elif layout == 1:
        head = ["Item code", "Description", "Rate", "Qty", "Amount"]
        cells = lambda n, li, c: [c, e(li.description), a(li.unit_price), s["qty"](li.quantity), a(li.line_total)]  # noqa: E731
    else:
        head = ["Description", "Quantity", "Price", "Total"]
        cells = lambda n, li, c: [e(li.description), s["qty"](li.quantity), a(li.unit_price), a(li.line_total)]  # noqa: E731
    first_num = len(head) - 3  # the last three columns are numbers
    th = "".join(f"<th{' class=r' if k >= first_num else ''}>{h}</th>" for k, h in enumerate(head))
    rows = "".join(
        "<tr>" + "".join(f"<td{' class=r' if k >= first_num else ''}>{v}</td>"
                         for k, v in enumerate(cells(n, li, c))) + "</tr>"
        for n, (li, c) in enumerate(zip(inv.line_items, s["codes"]), 1)
    )

    sums = []
    if inv.subtotal is not None:
        sums.append(("Subtotal", a(inv.subtotal)))
    if inv.discount:
        shown = f"({a(inv.discount)})" if layout == 1 else "-" + a(inv.discount)
        sums.append((f"Discount ({s['discount_pct']}%)", shown))
    sums += [(label, a(amt)) for label, amt in s["tax_parts"]]
    if len(s["tax_parts"]) > 1:
        sums.append(("Total tax", a(inv.tax)))
    sums.append(("<b>Total</b>" if layout != 1 else "<b>Amount due</b>", f"<b>{a(inv.total)}</b>"))
    sums_html = "".join(f"<tr><td class=r>{k}</td><td class=r>{v}</td></tr>" for k, v in sums)
    meta_html = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in meta)
    sup = f"<b>{e(inv.supplier.name)}</b><br>{e(inv.supplier.address)}"
    bank = (f"<p class=small>Payment by bank transfer to {e(inv.supplier.name)}, account no. {s['account']}. "
            f"Please quote order {s['order_no']} with your payment. Thank you for your business.</p>")

    if layout == 0:  # ship-to printed first, on the left
        # MuPDF overlaps table cells without an explicit width
        parties = (f"<td style='width:50%'><b>Ship to:</b><br>{ship}</td><td style='width:50%'>" if ship
                   else "<td style='width:100%'>") + f"<b>Bill to:</b><br>{buyer}</td>"
        top = (f"<h1>INVOICE</h1><table class=w><tr><td style='width:55%'>{sup}</td>"
               f"<td style='width:45%'><table>{meta_html}</table></td></tr></table>"
               f"<table class=w><tr>{parties}</tr></table>")
    elif layout == 1:
        top = (f"<h2>{e(inv.supplier.name)}</h2><p>{e(inv.supplier.address)}</p><table>{meta_html}</table>"
               f"<p><b>Billed to</b><br>{buyer}</p>" + (f"<p><b>Deliver to</b><br>{ship}</p>" if ship else ""))
    else:
        top = (f"<p>{sup}</p><h2>Invoice</h2><table>{meta_html}</table><p>Customer: {buyer}</p>"
               + (f"<p>Delivery address: {ship}</p>" if ship else ""))
    return f"{top}<table class='w items'><tr>{th}</tr>{rows}</table><table class=sums>{sums_html}</table>{bank}"


def css(font: tuple[str, str]) -> str:
    regular, bold = font
    return f"""
@font-face {{font-family: inv; src: url({regular}.ttf)}}
@font-face {{font-family: inv; src: url({bold}.ttf); font-weight: bold}}
body {{font-family: inv, sans-serif; font-size: 10pt}}
table.w {{width: 100%}} .items th {{border-bottom: 1px solid black; text-align: left}}
.items td {{border-bottom: 1px solid #ccc; padding: 2px}} .r {{text-align: right}}
.sums {{margin-top: 10px; margin-left: 300px}} .small {{font-size: 8pt; color: #555}}
"""


def write_pdf(html: str, path: Path, font: tuple[str, str] = FONTS[0]) -> None:
    """Render HTML to a PDF, adding A4 pages until all content is placed.

    Note: MuPDF writes a wrong text layer for symbols such as euro and pound; the page
    image is right, and ingestion renders PDFs to images, so this does not matter.
    """
    archive = pymupdf.Archive(str(FONT_DIR)) if FONT_DIR.exists() else None
    story = pymupdf.Story(html, user_css=css(font), archive=archive)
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
    """Turn a one-page PDF into a phone-photo-like JPG: skewed, tilted, unevenly lit, blurred, compressed."""
    pix = pymupdf.open(pdf)[0].get_pixmap(dpi=110)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    w, h = img.size
    jitter = lambda: rng.uniform(0, 0.03)  # noqa: E731
    # source corners (upper-left, lower-left, lower-right, upper-right) moved inwards: a perspective skew
    quad = (w * jitter(), h * jitter(), w * jitter(), h * (1 - jitter()),
            w * (1 - jitter()), h * (1 - jitter()), w * (1 - jitter()), h * jitter())
    img = img.transform((w, h), Image.QUAD, quad, resample=Image.BICUBIC)
    img = img.rotate(rng.uniform(-4, 4), expand=True, fillcolor=(205, 200, 190), resample=Image.BICUBIC)
    strength = rng.uniform(0.2, 0.4)  # a shadow falling from one side
    shade = Image.linear_gradient("L").rotate(rng.choice([0, 90, 180, 270])).resize(img.size)
    shade = shade.point(lambda v: 255 - int(v * strength))
    img = ImageChops.multiply(img, Image.merge("RGB", [shade] * 3))
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.6, 1.1)))
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.85, 0.95))
    if rng.random() < 0.3:
        img = ImageOps.grayscale(img).convert("RGB")
    img.save(jpg, quality=40)


def main(out: Path) -> None:
    """Write files/own_XX.(pdf|jpg) and ground_truth/own_XX.json for all invoices."""
    files, gt = out / "files", out / "ground_truth"
    files.mkdir(parents=True, exist_ok=True)
    gt.mkdir(parents=True, exist_ok=True)
    for old in [*files.glob("own_*"), *gt.glob("own_*")]:  # a file can switch between PDF and JPG
        old.unlink()
    rng = random.Random(SEED)
    for i in range(COUNT):
        inv, style = make_invoice(i, rng)
        stem = f"own_{i:02d}"
        pdf = files / f"{stem}.pdf"
        write_pdf(render_html(inv, style), pdf, style["font"])
        if i in PHOTOS:
            pdf_to_photo(pdf, files / f"{stem}.jpg", rng)
            pdf.unlink()
        (gt / f"{stem}.json").write_text(inv.model_dump_json(indent=2), encoding="utf-8")
    print(f"wrote {COUNT} invoices to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
