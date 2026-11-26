"""Listing copy, discovery prompts and review test cases for the five plugins.

Phrases in the descriptions are the ones the demand research found people type.
Each plugin: 5 positive + 3 negative review cases (the directory's MCP review requirement),
plus a golden prompt set (direct / indirect / negative) for discovery testing in ChatGPT.
"""

def P(desc, prompt, tool, expect):
    return {"description": desc, "prompt": prompt, "tools_triggered": [tool], "expected_behavior": expect}

def N(desc, prompt):
    return {"description": desc, "prompt": prompt}

PLUGINS = {
"invoice-generator": dict(
    display="Invoice Generator PDF", short="Make a PDF invoice in seconds", category="Productivity", color="#1F6FEB",
    glyph="INV", tool="create_invoice",
    keywords=["invoice generator", "free invoice generator", "invoice builder", "create invoice", "invoice maker", "invoice pdf", "bill client"],
    long=("Invoice generator for freelancers and small businesses. Tell ChatGPT who you are billing and what for, and get a "
          "clean, ready-to-send PDF invoice: line items, quantities, discount, sales tax or VAT, payment terms and due date "
          "all calculated for you. No account or sign-up. The PDF link stays live for 7 days. This tool creates the invoice "
          "document only; it does not send it, take payment, or sync with accounting software."),
    capabilities=["Create a PDF invoice from line items", "Calculate tax, discount, totals and due date", "Support USD, EUR, GBP and other currencies"],
    prompts=["Create an invoice for 12 hours of consulting at $95/hour", "Make an invoice for my client with 8.25% sales tax, Net 15", "Invoice generator: bill Acme Co for 3 items"],
    positive=[
        P("Simple hourly invoice", "Create an invoice from Lee Design Studio to Brightpath Media for 12 hours of logo design at $95 an hour, Net 30.", "create_invoice", "Returns a PDF link; total $1,140.00; due date 30 days after issue."),
        P("Tax and mixed taxable lines", "Make an invoice from Rivera Plumbing LLC to Harborview Dental: 3.5 hours labor at $125 (not taxable), 22 ft of PEX pipe at $2.85 and 2 valves at $38.50, 10.3% sales tax on materials, due in 15 days.", "create_invoice", "Subtotal $577.20, tax $14.39 on materials only, total $591.59, PDF link returned."),
        P("Discount and non-USD currency", "Invoice generator: bill Nordlicht GmbH in EUR for 2 website audits at 450 each with a 10% discount and 19% VAT. From Kestrel Web Ltd.", "create_invoice", "Subtotal €900.00, discount €90.00, VAT €153.90, total €963.90, PDF link returned."),
        P("Custom invoice number and note", "I need invoice number INV-2207 dated 2026-11-02 from Oak & Iron Carpentry to Maria Santos for a custom bookshelf, $1,850, due on receipt. Add the note 'Thank you for your business'.", "create_invoice", "Invoice INV-2207, due 2026-11-02, total $1,850.00, note printed, PDF link returned."),
        P("Indirect phrasing without the word generator", "My client still owes me for last month: 40 hours of bookkeeping at $55/hr. I'm Tally Books, they're Greenleaf Nursery. Can you put together the bill so I can email it?", "create_invoice", "Calls the tool and returns a PDF invoice for $2,200.00."),
    ],
    negative=[
        N("General knowledge question, no document wanted", "What does Net 30 mean on an invoice?"),
        N("Price proposal before work starts belongs to a quote tool", "Write up an estimate for a kitchen remodel I haven't started yet."),
        N("Unrelated accounting task", "Explain the difference between accrual and cash accounting."),
    ],
    golden_indirect=["I finished a job for a client, how do I bill them?", "Need something to send my customer so they pay me $600 for the photo shoot", "can you make me a bill for 3 hrs tutoring at $40"],
),
"quote-estimate-builder": dict(
    display="Quote & Estimate Builder", short="PDF quotes and job estimates", category="Productivity", color="#8250DF",
    glyph="QTE", tool="create_quote",
    keywords=["quote template", "estimate template", "free quote template", "job estimate template", "quotation template", "estimate maker", "free estimate generator"],
    long=("Turn a job description into a professional quote or estimate PDF. Works like a quote template or estimate template "
          "that fills itself in: priced line items, optional add-ons shown separately, tax, deposit to start, a valid-until "
          "date and an acceptance signature line. Built for contractors, trades, freelancers and agencies. No account needed. "
          "The tool prepares the document; it does not send it or collect e-signatures."),
    capabilities=["Create a quote or job estimate PDF", "List optional add-ons outside the total", "Calculate tax, deposit and valid-until date"],
    prompts=["Make an estimate for a bathroom remodel with a 40% deposit", "Create a quote for 3 line items valid for 30 days", "Job estimate template for a fence installation"],
    positive=[
        P("Contractor estimate with deposit", "Make an estimate from Rivera Plumbing LLC for Dana Whitfield: tankless water heater $1,899, vent kit $640, 9 hours labor at $125 (labor not taxed), 8.1% tax, 40% deposit, valid 21 days.", "create_quote", "Estimate PDF link; total $3,869.66; deposit $1,547.86; valid-until 21 days after issue."),
        P("Fixed-price quote", "Create a quote from Pixel & Pine Studio to Corvid Coffee for a brand refresh: logo redesign $2,400, brand guidelines $1,200, valid for 30 days.", "create_quote", "Quote PDF link with total $3,600.00 and a signature line."),
        P("Optional add-on excluded from total", "Quote for lawn care from GreenEdge Lawn to Tom Baker: weekly mowing for 4 weeks at $55 each, and optionally aeration for $140 if he wants it.", "create_quote", "Total $220.00; aeration listed as optional ($140.00) and not in the total."),
        P("Template-style phrasing", "I need a job estimate template filled in for painting 3 rooms at $450 each plus $180 in paint. I'm Brushworks Painting, customer is Elena Ruiz.", "create_quote", "Estimate PDF with estimated total $1,530.00."),
        P("Bid with discount", "Put together a bid from Summit Roofing to Lakeside HOA: roof inspection for 12 units at $150 each with a 10% volume discount.", "create_quote", "Subtotal $1,800.00, discount $180.00, total $1,620.00, PDF link returned."),
    ],
    negative=[
        N("Billing for finished work belongs to an invoice tool", "Send a bill to my client for the work I completed last week."),
        N("Pricing advice, no document", "How much do plumbers usually charge per hour in Texas?"),
        N("Narrative proposal, not a priced quote", "Write a two-page proposal explaining why our agency is the best fit."),
    ],
    golden_indirect=["A customer asked what it would cost to redo their deck, I need to give them something official", "how do I write up pricing for a job before I start", "need a bid for cleaning 3 offices at $200 each"],
),
"time-card-calculator": dict(
    display="Time Card Calculator", short="Hours, overtime and gross pay", category="Productivity", color="#1A7F37",
    glyph="HRS", tool="calculate_timecard",
    keywords=["time card calculator", "timecard calculator", "work hours calculator", "hours worked calculator", "timesheet calculator", "hours calculator with lunch", "overtime calculator"],
    long=("Time card calculator for employees, managers and small-business owners. Paste clock-in and clock-out times and get "
          "hours worked per person per week, with unpaid lunch breaks subtracted, overnight shifts handled, optional rounding, "
          "weekly and daily overtime split out, and gross pay when you give an hourly rate. Includes an Excel timesheet to "
          "download. Results are gross figures before taxes; this is not payroll or legal advice."),
    capabilities=["Total work hours from clock-in and clock-out times", "Split regular and overtime hours by week", "Calculate gross pay and export an Excel timesheet"],
    prompts=["Time card calculator: Mon 8:00-4:30, Tue 8:15-5:00, 30 min lunch", "How many hours did I work this week with overtime after 40?", "Calculate timesheet hours and pay at $22/hour"],
    positive=[
        P("One week with lunch breaks", "Time card calculator: Monday 8:00 to 4:30, Tuesday 8:15 to 5:00, Wednesday 7:45 to 4:15, each with a 30 minute lunch, week of Nov 16 2026. How many hours did Sam work?", "calculate_timecard", "Returns 24.25 total hours for Sam and an Excel link."),
        P("Overtime and pay", "Marcus worked Nov 16-20 2026: 7:00-16:30, 7:00-17:00, 7:00-18:00, 7:00-16:30 and 7:00-15:00, 30 minute break each day, $31.50 an hour. What's his regular, overtime and gross pay?", "calculate_timecard", "45.5 total hours, 40 regular, 5.5 overtime, gross pay $1,519.88."),
        P("Overnight shift", "I clocked in at 10 PM on Nov 20 2026 and out at 6:15 AM. 30 minute break. How long was my shift?", "calculate_timecard", "7.75 hours, with a note that the shift was treated as overnight."),
        P("Two employees, daily overtime", "Calculate the timesheet for Ana and Ben on 2026-11-17: Ana 6:00-17:00 with 60 min break, Ben 9:00-17:30 with 30 min break. Use daily overtime after 8 hours.", "calculate_timecard", "Ana 10 hours (8 regular, 2 overtime); Ben 8 hours (no overtime)."),
        P("Rounding to quarter hours", "Work hours calculator with 15 minute rounding: Nov 18 2026 in 7:02 out 16:35, 30 minute lunch, employee Jo.", "calculate_timecard", "9.0 hours after rounding 543 minutes to the nearest 15."),
    ],
    negative=[
        N("Tax withholding is out of scope", "How much federal income tax will be withheld from a $1,500 paycheck?"),
        N("Date arithmetic that is not a work shift", "How many days are there between March 3 and June 19?"),
        N("Legal question, no calculation", "Is my employer allowed to make me work through lunch in Ohio?"),
    ],
    golden_indirect=["I worked 8:30 to 5 every day this week with a half hour lunch, what's my total", "figure out my crew's overtime from these punch times", "clocked in 6:58 clocked out 3:12, how long is that minus a 45 min break"],
),
"margin-markup-calculator": dict(
    display="Margin & Markup Calculator", short="Profit margin, markup, pricing", category="Finance", color="#BF8700",
    glyph="%", tool="calculate_margin_markup",
    keywords=["profit margin calculator", "markup calculator", "gross margin calculator", "margin calculator", "calculate markup", "markup percentage calculator", "selling price calculator"],
    long=("Profit margin calculator and markup calculator in one. Give a cost and a selling price to see profit, gross margin % "
          "and markup %; or give a cost and a target margin or markup to get the price to charge. Works for one product or a "
          "whole price list, with blended totals and an Excel price sheet. Covers gross margin only: overhead, taxes and net "
          "profit are not included. Not for stock-trading margin."),
    capabilities=["Calculate gross margin and markup from cost and price", "Find the price for a target margin or markup", "Price a whole product list and export to Excel"],
    prompts=["Profit margin calculator: cost $12, price $20", "What should I charge for a 40% margin on a $7.50 cost?", "Markup calculator for my price list"],
    positive=[
        P("Margin from cost and price", "Profit margin calculator: my cost is $12 and I sell for $20.", "calculate_margin_markup", "Profit $8.00, margin 40.00%, markup 66.67%."),
        P("Price from target margin", "What should I charge for a 40% margin on an item that costs me $7.50?", "calculate_margin_markup", "Price $12.50, profit $5.00, markup 66.67%."),
        P("Price from target markup", "Markup calculator: cost $48, I want 65% markup. What's the selling price and the margin?", "calculate_margin_markup", "Price $79.20, margin 39.39%."),
        P("Price list with blended totals", "Here's my price list: candle cost 3.10 sells 12, diffuser cost 6.40 sells 24, soap cost 1.20 sells 6. I sell 200, 80 and 350 a month. What are my margins overall?", "calculate_margin_markup", "Per-item margins 74.17%, 73.33%, 80.00%; blended margin 75.83%; Excel link returned."),
        P("Indirect wording", "I buy shirts at $9 each. How much do I need to sell them for to keep half of every sale as profit?", "calculate_margin_markup", "Uses a 50% target margin; price $18.00."),
    ],
    negative=[
        N("Brokerage margin is a different topic", "How much margin do I need to buy 100 shares of a $50 stock at 50% initial margin?"),
        N("Net profit and tax question", "What will my net income be after self-employment tax on $80,000?"),
        N("Conceptual question, no numbers", "Why do restaurants have lower margins than software companies?"),
    ],
    golden_indirect=["I pay $4 a unit and sell at $10, am I making enough?", "what's the difference between what I pay and charge as a percent, cost 30 price 45", "how do I price something that costs me 18 so I make 35%"],
),
"pdf-to-excel": dict(
    display="PDF to Excel Converter", short="Turn PDF tables into Excel", category="Productivity", color="#CF222E",
    glyph="XLS", tool="convert_pdf_to_excel",
    keywords=["pdf to excel", "convert pdf to excel", "pdf to excel converter", "pdf to xlsx", "pdf table to excel", "bank statement to excel", "pdf to spreadsheet"],
    long=("PDF to Excel converter. Attach a PDF and get a real .xlsx workbook back: every table on its own sheet, rows and "
          "columns kept, amounts stored as numbers you can sum, and tables that continue across pages joined into one. Good "
          "for statements, price lists, reports and invoices. Works on PDFs with selectable text; scanned or photographed "
          "PDFs are not supported because the tool has no OCR. Uploaded PDFs are processed and not kept."),
    capabilities=["Convert PDF tables to an Excel workbook", "Keep numbers as numbers and merge multi-page tables", "Choose specific pages to convert"],
    prompts=["Convert this PDF to Excel", "Pull the table out of this statement into a spreadsheet", "PDF to Excel, pages 2-4 only"],
    positive=[
        P("Convert an attached statement", "Convert this PDF to Excel.", "convert_pdf_to_excel", "Returns an .xlsx link with one sheet per table and a preview of the first rows."),
        P("Indirect wording", "I need the transactions in this statement in a spreadsheet so I can sort them.", "convert_pdf_to_excel", "Calls the tool with the attached PDF and returns the workbook link."),
        P("Page range", "PDF to Excel, but only page 2 of this file.", "convert_pdf_to_excel", "Reads only page 2 and returns the tables found there."),
        P("Multi-page table", "This price list runs over several pages. Can you get it into one Excel sheet?", "convert_pdf_to_excel", "Joins the continued table into a single sheet and reports the row count."),
        P("Scanned PDF is reported, not guessed", "Convert this scanned receipt PDF to Excel.", "convert_pdf_to_excel", "Returns no workbook and a warning that the PDF has no text layer and needs OCR."),
    ],
    negative=[
        N("Summarizing is not conversion", "Summarize the key points of this PDF report."),
        N("Different target format", "Convert this PDF to a Word document."),
        N("PDF editing", "Merge these two PDFs into one file."),
    ],
    golden_indirect=["get the numbers out of this file so I can add them up", "can you make this statement editable in a sheet", "I have a supplier price list as a pdf and need it in rows and columns"],
    attachments_note="Positive cases need a PDF attachment: use tests/fixtures/northside-statement-oct-2026.pdf (hosted at a public URL) as file_attachment_urls.",
),
}
