"""Invoice generator and quote/estimate generator."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from common import user_error, NOAUTH_META, inquiry_url, log_event, money, new_run_id, save_file
from docs_pdf import render_commercial_doc

WRITE_FILE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False, idempotentHint=False)


def r2(x: float | Decimal) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class Party(BaseModel):
    name: str = Field(description="Business or person name, e.g. 'Rivera Plumbing LLC'")
    address: str | None = Field(None, description="Postal address; use line breaks between lines")
    email: str | None = None
    phone: str | None = None
    tax_id: str | None = Field(None, description="Tax or VAT number to print, if any")


class LineItem(BaseModel):
    description: str = Field(description="What was sold or done, e.g. 'Water heater installation'")
    quantity: float = Field(gt=0, description="Units or hours, e.g. 3 or 1.5")
    unit_price: float = Field(description="Price per unit before tax, e.g. 95.00. Negative for a credit line.")
    unit: str | None = Field(None, description="Optional unit label such as 'hrs' or 'ea'")
    taxable: bool = Field(True, description="False if this line is exempt from tax")


class QuoteItem(LineItem):
    optional: bool = Field(False, description="True for an add-on the client may decline; shown but excluded from the total")


class DocResult(BaseModel):
    document_number: str
    currency: str
    subtotal: float
    discount: float
    tax: float
    total: float
    total_formatted: str
    key_date_label: str
    key_date: str
    line_count: int
    pdf_url: str = Field(description="Download link for the finished PDF. Give this link to the user.")
    link_expires_in_days: int = 7
    optional_items_total: float | None = None
    deposit_due: float | None = None
    help_url: str = Field(description="Where the user can ask the publisher for a custom version of this tool")


def _compute(items: list, discount_percent: float, tax_rate_percent: float):
    rows, subtotal, taxable_base, optional_total = [], Decimal("0"), Decimal("0"), Decimal("0")
    for it in items:
        amount = Decimal(str(it.quantity)) * Decimal(str(it.unit_price))
        optional = getattr(it, "optional", False)
        rows.append({"description": it.description, "quantity": it.quantity, "unit": it.unit,
                     "unit_price": it.unit_price, "amount": r2(amount), "optional": optional})
        if optional:
            optional_total += amount
            continue
        subtotal += amount
        if it.taxable:
            taxable_base += amount
    disc_rate = Decimal(str(discount_percent)) / 100
    discount = subtotal * disc_rate
    tax = (taxable_base * (1 - disc_rate)) * Decimal(str(tax_rate_percent)) / 100
    total = subtotal - discount + tax
    return rows, r2(subtotal), r2(discount), r2(tax), r2(total), r2(optional_total)


def build_invoice_server() -> MCPServer:
    server = MCPServer(
        name="starnet-invoice-generator",
        title="Invoice Generator",
        instructions=(
            "Creates a finished PDF invoice from line items and returns a download link plus the computed totals. "
            "Call create_invoice once you know who is billing whom and the line items; do not ask for optional "
            "fields the user has not mentioned. Always show the user the pdf_url. Figures are computed by the "
            "tool: report its totals, do not recompute them."
        ),
        version="0.1.0",
    )

    @server.tool(
        name="create_invoice",
        title="Create invoice PDF",
        description=(
            "Use this when the user wants to create, make, generate or build an invoice or bill for a client "
            "(for example 'invoice generator', 'make an invoice for 12 hours at $85', 'bill my client'). "
            "Computes line amounts, discount, tax and total, sets the due date from payment terms, and returns a "
            "link to a ready-to-send PDF invoice. Does not send the invoice, collect payment, or store it in "
            "accounting software. Do not use for quotes or estimates (prices proposed before work is agreed), "
            "receipts for payments already received, or to look up existing invoices."
        ),
        annotations=WRITE_FILE,
        meta={**NOAUTH_META, "openai/toolInvocation/invoking": "Building your invoice",
              "openai/toolInvocation/invoked": "Invoice ready"},
    )
    def create_invoice(
        seller: Party = Field(description="Who is issuing the invoice"),
        client: Party = Field(description="Who is being billed"),
        line_items: list[LineItem] = Field(min_length=1, max_length=100),
        invoice_number: str | None = Field(None, description="e.g. 'INV-1042'. If omitted one is made from the date."),
        issue_date: date | None = Field(None, description="ISO date YYYY-MM-DD; defaults to today (UTC)"),
        payment_terms_days: int = Field(30, ge=0, le=365, description="Net days until due, e.g. 30 for Net 30. 0 = due on receipt."),
        currency: str = Field("USD", min_length=3, max_length=3, description="ISO 4217 code, e.g. USD, EUR, GBP"),
        tax_rate_percent: float = Field(0, ge=0, le=100, description="Sales tax or VAT percent applied to taxable lines, e.g. 8.25"),
        discount_percent: float = Field(0, ge=0, le=100, description="Percent discount applied to the subtotal before tax"),
        notes: str | None = Field(None, max_length=1500, description="Payment instructions or a thank-you note to print"),
    ) -> DocResult:
        run_id = new_run_id()
        log_event("invoice-generator", "tool_called", run_id, tool="create_invoice")
        try:
            issued = issue_date or date.today()
            due = issued + timedelta(days=payment_terms_days)
            number = invoice_number or f"INV-{issued:%Y%m%d}-{run_id[:4].upper()}"
            cur = currency.upper()
            rows, subtotal, discount, tax, total, _ = _compute(line_items, discount_percent, tax_rate_percent)
            totals = [("Subtotal", money(subtotal, cur), False)]
            if discount:
                totals.append((f"Discount ({discount_percent:g}%)", money(-discount, cur), False))
            if tax_rate_percent:
                totals.append((f"Tax ({tax_rate_percent:g}%)", money(tax, cur), False))
            totals.append(("Amount due", money(total, cur), True))
            terms = "Due on receipt" if payment_terms_days == 0 else f"Net {payment_terms_days}"
            pdf = render_commercial_doc(
                kind="INVOICE", number=number,
                meta_rows=[("Invoice no.", number), ("Issued", issued.isoformat()), ("Due", due.isoformat()), ("Terms", terms)],
                seller=seller.model_dump(), client=client.model_dump(), rows=rows, totals=totals, currency=cur, notes=notes,
            )
            url = save_file("invoice-generator", run_id, pdf, f"{number}.pdf")
            log_event("invoice-generator", "tool_completed", run_id, tool="create_invoice", lines=len(rows))
            return DocResult(
                document_number=number, currency=cur, subtotal=subtotal, discount=discount, tax=tax, total=total,
                total_formatted=money(total, cur), key_date_label="due_date", key_date=due.isoformat(),
                line_count=len(rows), pdf_url=url, help_url=inquiry_url("invoice-generator", run_id),
            )
        except Exception as exc:
            log_event("invoice-generator", "tool_failed", run_id, tool="create_invoice", error=type(exc).__name__)
            raise user_error(exc) from exc

    return server


def build_quote_server() -> MCPServer:
    server = MCPServer(
        name="starnet-quote-estimate-builder",
        title="Quote & Estimate Builder",
        instructions=(
            "Creates a PDF quote or job estimate with line items, optional add-ons, tax, a deposit amount, an "
            "expiry date and an acceptance signature block. Call create_quote once you know the business, the "
            "customer and the priced items. Always show the user the pdf_url. Report the tool's totals as given."
        ),
        version="0.1.0",
    )

    @server.tool(
        name="create_quote",
        title="Create quote or estimate PDF",
        description=(
            "Use this when the user wants to write up a price quote, quotation, job estimate or bid for a customer "
            "before work starts (for example 'quote template', 'estimate template', 'make an estimate for a "
            "bathroom remodel'). Computes line amounts, tax and total, lists optional add-ons separately, works "
            "out the deposit, and returns a link to a PDF with a valid-until date and a signature line. Does not "
            "send the quote or collect a signature online. Do not use to bill for completed work (that is an "
            "invoice), to write a long narrative proposal, or to work out what price to charge."
        ),
        annotations=WRITE_FILE,
        meta={**NOAUTH_META, "openai/toolInvocation/invoking": "Building your quote",
              "openai/toolInvocation/invoked": "Quote ready"},
    )
    def create_quote(
        seller: Party = Field(description="The business giving the quote"),
        client: Party = Field(description="The customer receiving it"),
        line_items: list[QuoteItem] = Field(min_length=1, max_length=100),
        document_type: str = Field("quote", pattern="^(quote|estimate)$", description="'quote' for a fixed price, 'estimate' for an approximate one"),
        project_title: str | None = Field(None, max_length=120, description="Short job name, e.g. 'Kitchen backsplash retile'"),
        quote_number: str | None = None,
        issue_date: date | None = Field(None, description="ISO date; defaults to today (UTC)"),
        valid_for_days: int = Field(30, ge=1, le=365, description="How long the price holds"),
        currency: str = Field("USD", min_length=3, max_length=3),
        tax_rate_percent: float = Field(0, ge=0, le=100),
        discount_percent: float = Field(0, ge=0, le=100),
        deposit_percent: float = Field(0, ge=0, le=100, description="Deposit required to start, as a percent of the total, e.g. 50"),
        notes: str | None = Field(None, max_length=1500, description="Scope notes, exclusions or terms to print"),
    ) -> DocResult:
        run_id = new_run_id()
        plugin = "quote-estimate-builder"
        log_event(plugin, "tool_called", run_id, tool="create_quote")
        try:
            issued = issue_date or date.today()
            valid_until = issued + timedelta(days=valid_for_days)
            prefix = "QUO" if document_type == "quote" else "EST"
            number = quote_number or f"{prefix}-{issued:%Y%m%d}-{run_id[:4].upper()}"
            cur = currency.upper()
            rows, subtotal, discount, tax, total, optional_total = _compute(line_items, discount_percent, tax_rate_percent)
            deposit = r2(Decimal(str(total)) * Decimal(str(deposit_percent)) / 100)
            totals = [("Subtotal", money(subtotal, cur), False)]
            if discount:
                totals.append((f"Discount ({discount_percent:g}%)", money(-discount, cur), False))
            if tax_rate_percent:
                totals.append((f"Tax ({tax_rate_percent:g}%)", money(tax, cur), False))
            totals.append(("Total" if document_type == "quote" else "Estimated total", money(total, cur), True))
            if deposit:
                totals.append((f"Deposit to start ({deposit_percent:g}%)", money(deposit, cur), False))
            meta_rows = [(f"{document_type.title()} no.", number), ("Issued", issued.isoformat()), ("Valid until", valid_until.isoformat())]
            if project_title:
                meta_rows.append(("Project", project_title))
            footer = ["", "Accepted by: ______________________________    Date: ______________",
                      f"Signing accepts this {document_type} and its terms."]
            if document_type == "estimate":
                footer.append("This is an estimate; the final price may vary with actual quantities and site conditions.")
            pdf = render_commercial_doc(
                kind=document_type.upper(), number=number, meta_rows=meta_rows, seller=seller.model_dump(),
                client=client.model_dump(), rows=rows, totals=totals, currency=cur, notes=notes, footer_block=footer,
            )
            url = save_file(plugin, run_id, pdf, f"{number}.pdf")
            log_event(plugin, "tool_completed", run_id, tool="create_quote", lines=len(rows))
            return DocResult(
                document_number=number, currency=cur, subtotal=subtotal, discount=discount, tax=tax, total=total,
                total_formatted=money(total, cur), key_date_label="valid_until", key_date=valid_until.isoformat(),
                line_count=len(rows), pdf_url=url, optional_items_total=optional_total or None,
                deposit_due=deposit or None, help_url=inquiry_url(plugin, run_id),
            )
        except Exception as exc:
            log_event(plugin, "tool_failed", run_id, tool="create_quote", error=type(exc).__name__)
            raise user_error(exc) from exc

    return server
