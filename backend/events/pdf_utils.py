"""Pure-Python vector PDF 1.4 generator for Quotations & Booking Confirmations."""

from decimal import Decimal


def _pdf_escape(text: str) -> str:
    safe = (text or '').encode('latin-1', 'replace').decode('latin-1')
    return safe.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _build_pdf_document(commands: list[str]) -> bytes:
    stream = '\n'.join(commands).encode('latin-1', 'replace')
    objects = [
        b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
        b'2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n',
        b'3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>\nendobj\n',
        b'4 0 obj\n<< /Length ' + str(len(stream)).encode('ascii') + b' >>\nstream\n' + stream + b'\nendstream\nendobj\n',
        b'5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
        b'6 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n',
    ]

    pdf = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f'xref\n0 {len(objects) + 1}\n'.encode('ascii'))
    pdf.extend(b'0000000000 65535 f \n')
    for off in offsets[1:]:
        pdf.extend(f'{off:010d} 00000 n \n'.encode('ascii'))
    pdf.extend(
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n'.encode('ascii')
    )
    return bytes(pdf)


def generate_quotation_pdf_bytes(enquiry) -> bytes:
    """Generates a branded Quotation & Payment Schedule PDF for an Enquiry."""
    event = enquiry.event
    vendor = event.client
    venue_name = event.venue.name if event.venue else 'To Be Confirmed'
    venue_addr = event.venue.address if event.venue else ''
    quote_ref = enquiry.quote_reference or f"EY-QT-{enquiry.id:05d}"

    items = enquiry.quote_items or [
        {
            'description': f"{event.title} ({enquiry.package_tier} Package)",
            'qty': 1,
            'unit_price': float(enquiry.quote_amount or event.price or 0),
        }
    ]
    subtotal = Decimal('0.00')
    for it in items:
        qty = Decimal(str(it.get('qty', 1)))
        unit = Decimal(str(it.get('unit_price', 0)))
        subtotal += qty * unit

    discount = Decimal(str(enquiry.quote_discount or 0))
    tax_rate = Decimal(str(enquiry.quote_tax_rate or 0))
    taxable = max(Decimal('0.00'), subtotal - discount)
    tax_amt = (taxable * tax_rate / Decimal('100')).quantize(Decimal('0.01'))
    grand_total = (taxable + tax_amt).quantize(Decimal('0.01'))
    if enquiry.quote_amount and Decimal(str(enquiry.quote_amount)) > 0 and not enquiry.quote_items:
        grand_total = Decimal(str(enquiry.quote_amount)).quantize(Decimal('0.01'))

    deposit_due = (grand_total * Decimal('0.20')).quantize(Decimal('0.01'))
    paid_amt = Decimal(str(enquiry.deposit_amount or 0))
    if enquiry.is_paid_full:
        paid_amt = grand_total
    balance_due = max(Decimal('0.00'), grand_total - paid_amt)

    cmds = [
        # Brand Header Banner (Amethyst #7B5C8E)
        '0.482 0.361 0.557 rg',
        '0 712 612 80 re f',
        '1 1 1 rg',
        'BT /F2 19 Tf 40 758 Td (ETERNALLY YOURS) Tj ET',
        'BT /F1 8 Tf 40 746 Td (PLAN MY EVENTS) Tj ET',
        'BT /F1 9.5 Tf 40 726 Td (OFFICIAL EVENT QUOTATION & PAYMENT SCHEDULE) Tj ET',
        f'BT /F2 11 Tf 420 754 Td ({_pdf_escape(quote_ref)}) Tj ET',
        f'BT /F1 9 Tf 420 736 Td (Status: {_pdf_escape(enquiry.status)}) Tj ET',

        # Gold Accent Rule
        '0.831 0.686 0.216 rg',
        '40 704 532 2 re f',

        # Parties Block
        '0.165 0.125 0.188 rg',
        'BT /F2 11 Tf 40 680 Td (PREPARED FOR) Tj ET',
        f'BT /F1 10 Tf 40 664 Td (Client: {_pdf_escape(enquiry.name or (enquiry.user.username if enquiry.user else "Guest"))}) Tj ET',
        f'BT /F1 10 Tf 40 649 Td (Phone: {_pdf_escape(enquiry.mobile_number or "N/A")}) Tj ET',
        f'BT /F1 10 Tf 40 634 Td (Event Date: {_pdf_escape(str(enquiry.event_date or "TBD"))}) Tj ET',

        'BT /F2 11 Tf 320 680 Td (VENDOR DETAILS) Tj ET',
        f'BT /F1 10 Tf 320 664 Td (Vendor: {_pdf_escape(vendor.username)}) Tj ET',
        f'BT /F1 10 Tf 320 649 Td (Service: {_pdf_escape(event.title[:38])}) Tj ET',
        f'BT /F1 10 Tf 320 634 Td (Venue: {_pdf_escape((venue_name + " " + venue_addr)[:38])}) Tj ET',
        f'BT /F1 10 Tf 320 619 Td (Valid Until: {_pdf_escape(str(enquiry.quote_valid_until or "30 days"))}) Tj ET',

        # Table Header
        '0.941 0.922 0.957 rg',
        '40 582 532 22 re f',
        '0.165 0.125 0.188 rg',
        'BT /F2 10 Tf 48 589 Td (DESCRIPTION) Tj ET',
        'BT /F2 10 Tf 340 589 Td (QTY) Tj ET',
        'BT /F2 10 Tf 405 589 Td (UNIT PRICE) Tj ET',
        'BT /F2 10 Tf 495 589 Td (AMOUNT) Tj ET',
    ]

    y = 562
    for idx, it in enumerate(items[:10]):
        desc = str(it.get('description', 'Service item'))[:48]
        qty = Decimal(str(it.get('qty', 1)))
        unit = Decimal(str(it.get('unit_price', 0)))
        line_total = (qty * unit).quantize(Decimal('0.01'))
        cmds.extend([
            f'BT /F1 10 Tf 48 {y} Td ({_pdf_escape(desc)}) Tj ET',
            f'BT /F1 10 Tf 345 {y} Td ({_pdf_escape(str(qty))}) Tj ET',
            f'BT /F1 10 Tf 405 {y} Td (${_pdf_escape(f"{unit:,.2f}")}) Tj ET',
            f'BT /F1 10 Tf 495 {y} Td (${_pdf_escape(f"{line_total:,.2f}")}) Tj ET',
            '0.918 0.886 0.941 rg',
            f'40 {y - 7} 532 0.6 re f',
            '0.165 0.125 0.188 rg',
        ])
        y -= 24

    # Totals Box
    ty = max(250, y - 16)
    cmds.extend([
        '0.973 0.961 0.980 rg',
        f'320 {ty - 108} 252 120 re f',
        '0.165 0.125 0.188 rg',
        f'BT /F1 10 Tf 332 {ty - 4} Td (Subtotal:) Tj ET',
        f'BT /F1 10 Tf 485 {ty - 4} Td (${_pdf_escape(f"{subtotal:,.2f}")}) Tj ET',
        f'BT /F1 10 Tf 332 {ty - 20} Td (Discount:) Tj ET',
        f'BT /F1 10 Tf 485 {ty - 20} Td (-${_pdf_escape(f"{discount:,.2f}")}) Tj ET',
        f'BT /F1 10 Tf 332 {ty - 36} Td (Tax ({tax_rate}%):) Tj ET',
        f'BT /F1 10 Tf 485 {ty - 36} Td (${_pdf_escape(f"{tax_amt:,.2f}")}) Tj ET',
        f'BT /F2 12 Tf 332 {ty - 56} Td (Grand Total:) Tj ET',
        f'BT /F2 12 Tf 485 {ty - 56} Td (${_pdf_escape(f"{grand_total:,.2f}")}) Tj ET',
        f'BT /F1 10 Tf 332 {ty - 76} Td (20% Deposit Required:) Tj ET',
        f'BT /F1 10 Tf 485 {ty - 76} Td (${_pdf_escape(f"{deposit_due:,.2f}")}) Tj ET',
        f'BT /F1 10 Tf 332 {ty - 92} Td (Paid / Balance Due:) Tj ET',
        f'BT /F2 10 Tf 485 {ty - 92} Td (${_pdf_escape(f"{paid_amt:,.2f}")} / ${_pdf_escape(f"{balance_due:,.2f}")}) Tj ET',
    ])

    # Terms & Payment Instructions
    notes = enquiry.quote_notes or 'Thank you for choosing Eternally Yours.'
    terms = enquiry.quote_contract_terms or '20% deposit confirms your event date. Balance due prior to event.'
    cmds.extend([
        'BT /F2 11 Tf 40 200 Td (QUOTATION NOTES & CONTRACT TERMS) Tj ET',
        f'BT /F1 9 Tf 40 184 Td ({_pdf_escape(notes[:95])}) Tj ET',
        f'BT /F1 9 Tf 40 168 Td ({_pdf_escape(terms[:95])}) Tj ET',
        'BT /F1 9 Tf 40 152 Td (Cancellation policy: 60+ days 100%, 30-59 days 50%, under 30 days non-refundable minus 2% fee.) Tj ET',
        '0.482 0.361 0.557 rg',
        '40 72 532 1 re f',
        '0.435 0.384 0.459 rg',
        'BT /F1 8 Tf 40 56 Td (Generated securely by Eternally Yours Platform · Pay online via UPI, Card, or Net Banking in your Planning / Budget portal.) Tj ET',
    ])

    return _build_pdf_document(cmds)
