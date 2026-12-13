"""A saved bill as a one-page PDF (sent on WhatsApp). Same layout as the web app's printable bill."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import FirmSettings, Invoice, Party

TITLES = {"SALES": "Tax Invoice", "PURCHASE": "Purchase Bill", "SALES_RETURN": "Sales Return", "PURCHASE_RETURN": "Purchase Return"}


def _t(value: object) -> str:
    """The PDF core fonts are Latin-1 only: write rupees as Rs. and drop characters they cannot draw."""
    text = "" if value is None else str(value)
    return text.replace("₹", "Rs.").replace("−", "-").encode("latin-1", "replace").decode("latin-1")


def _money(value: object) -> str:
    return f"Rs. {float(value or 0):,.2f}"


def _qty(value: object) -> str:
    return f"{float(value or 0):g}"


def invoice_pdf(db: Session, invoice: Invoice) -> bytes:
    from fpdf import FPDF

    firm = db.get(FirmSettings, 1)
    party = db.get(Party, invoice.party_id) if invoice.party_id else None
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin

    # Header: shop on the left, bill title / number / date on the right.
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(width * 0.6, 8, _t(firm.firm_name if firm else "Voice Invoice"))
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(width * 0.4, 8, _t(TITLES.get(invoice.bill_type, "Bill")), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    left = [x for x in ((firm.address if firm else None), (f"Phone: {firm.phone}" if firm and firm.phone else None),
                        (f"GSTIN: {firm.gstin}" if firm and firm.gstin else None)) if x]
    right = [invoice.bill_number or "", invoice.bill_date.strftime("%d %b %Y") if invoice.bill_date else ""]
    for i in range(max(len(left), len(right))):
        pdf.cell(width * 0.6, 5, _t(left[i] if i < len(left) else ""))
        pdf.cell(width * 0.4, 5, _t(right[i] if i < len(right) else ""), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(3)

    # Bill to.
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _t(party.name if party else invoice.party_name or "Walk-in customer"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for extra in ((f"GSTIN: {party.gstin}" if party and party.gstin else None), (party.address if party else None)):
        if extra:
            pdf.cell(0, 5, _t(extra), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Items.
    cols = [(0.06, "#", "L"), (0.40, "Item", "L"), (0.14, "Qty", "R"), (0.14, "Rate", "R"), (0.08, "GST", "R"), (0.18, "Amount", "R")]
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(240, 240, 240)
    for share, label, align in cols:
        pdf.cell(width * share, 7, label, border="B", align=align, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for item in invoice.items:
        values = [str(item.line_no), item.product_name, f"{_qty(item.quantity)} {item.unit}", _money(item.rate),
                  f"{_qty(item.gst_rate)}%", _money(item.line_total)]
        for (share, _, align), value in zip(cols, values):
            pdf.cell(width * share, 7, _t(value)[:48], border="B", align=align)
        pdf.ln()
    pdf.ln(3)

    # Totals, right-aligned.
    rows = [("Subtotal", invoice.subtotal)]
    if invoice.discount_total:
        rows.append(("Discount", -float(invoice.discount_total)))
    if invoice.igst_total:
        rows.append(("IGST", invoice.igst_total))
    else:
        rows += [("CGST", invoice.cgst_total), ("SGST", invoice.sgst_total)]
    if invoice.freight:
        rows.append(("Freight", invoice.freight))
    if invoice.round_off:
        rows.append(("Round off", invoice.round_off))
    for label, value in rows:
        pdf.cell(width * 0.62, 6, "")
        pdf.cell(width * 0.18, 6, label)
        pdf.cell(width * 0.20, 6, _money(value), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(width * 0.62, 9, "")
    pdf.cell(width * 0.18, 9, "Grand total", border="T")
    pdf.cell(width * 0.20, 9, _money(invoice.grand_total), border="T", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(10)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.cell(0, 5, "Thank you!  -  Made by voice with CounterTalk", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
