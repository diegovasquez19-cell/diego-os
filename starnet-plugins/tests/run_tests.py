"""End-to-end test: connect to each plugin's MCP endpoint as a client, list tools,
call the tool with a realistic input, download the output file, and print results.

Usage: python tests/run_tests.py [base_url] [fixture_pdf_url]
The server must run with STARNET_ENV=test so these runs stay out of real-user stats.
"""
import asyncio, io, json, sys
import httpx
from mcp.client import Client

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8787"
PDF = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8799/northside-statement-oct-2026.pdf"
SELLER = {"name": "Rivera Plumbing LLC", "address": "418 Alder St\nTacoma, WA 98402", "email": "billing@riveraplumbing.example", "phone": "(253) 555-0142"}
CLIENT = {"name": "Harborview Dental Group", "address": "2200 Pacific Ave, Suite 310\nTacoma, WA 98402", "email": "ap@harborviewdental.example"}

CASES = [
 ("invoice-generator", "create_invoice", {
   "seller": SELLER, "client": CLIENT, "invoice_number": "INV-1042", "issue_date": "2026-11-20", "payment_terms_days": 15,
   "tax_rate_percent": 10.3, "notes": "Pay by ACH or check. 1.5% monthly late fee after the due date. Thank you!",
   "line_items": [
     {"description": "Emergency call-out, burst supply line (after hours)", "quantity": 1, "unit_price": 185.00, "taxable": False},
     {"description": "Labor: replace 3/4 in supply line and shutoff", "quantity": 3.5, "unit": "hrs", "unit_price": 125.00, "taxable": False},
     {"description": "3/4 in PEX-A pipe", "quantity": 22, "unit": "ft", "unit_price": 2.85},
     {"description": "Brass quarter-turn shutoff valve", "quantity": 2, "unit_price": 38.50},
     {"description": "Returning-customer credit", "quantity": 1, "unit_price": -50.00, "taxable": False}]}),
 ("quote-estimate-builder", "create_quote", {
   "seller": SELLER, "client": {"name": "Dana Whitfield", "address": "77 Cedar Ridge Rd\nGig Harbor, WA 98335"},
   "document_type": "estimate", "project_title": "Tankless water heater conversion", "issue_date": "2026-11-20",
   "valid_for_days": 21, "tax_rate_percent": 8.1, "deposit_percent": 40,
   "notes": "Includes haul-away of the old tank and permit filing. Excludes drywall repair.",
   "line_items": [
     {"description": "Tankless gas water heater, 199k BTU", "quantity": 1, "unit_price": 1899.00},
     {"description": "Stainless vent kit and gas line upsizing", "quantity": 1, "unit_price": 640.00},
     {"description": "Installation labor", "quantity": 9, "unit": "hrs", "unit_price": 125.00, "taxable": False},
     {"description": "City plumbing permit", "quantity": 1, "unit_price": 148.00, "taxable": False},
     {"description": "Recirculation pump add-on", "quantity": 1, "unit_price": 520.00, "optional": True}]}),
 ("time-card-calculator", "calculate_timecard", {
   "hourly_rates": [{"employee": "Marcus Lee", "hourly_rate": 31.50}, {"employee": "Priya Nair", "hourly_rate": 27.00}],
   "weekly_overtime_after_hours": 40, "round_to_minutes": 15,
   "shifts": [
     {"employee": "Marcus Lee", "work_date": "2026-11-16", "start": "07:02", "end": "16:35", "break_minutes": 30},
     {"employee": "Marcus Lee", "work_date": "2026-11-17", "start": "06:58", "end": "17:10", "break_minutes": 30},
     {"employee": "Marcus Lee", "work_date": "2026-11-18", "start": "07:00", "end": "18:05", "break_minutes": 45},
     {"employee": "Marcus Lee", "work_date": "2026-11-19", "start": "07:05", "end": "16:30", "break_minutes": 30},
     {"employee": "Marcus Lee", "work_date": "2026-11-20", "start": "22:00", "end": "03:15", "break_minutes": 0},
     {"employee": "Priya Nair", "work_date": "2026-11-16", "start": "08:00", "end": "16:30", "break_minutes": 30},
     {"employee": "Priya Nair", "work_date": "2026-11-17", "start": "08:00", "end": "16:30", "break_minutes": 30},
     {"employee": "Priya Nair", "work_date": "2026-11-19", "start": "08:10", "end": "14:40", "break_minutes": 0},
     {"employee": "Priya Nair", "work_date": "2026-11-21", "start": "09:00", "end": "13:00", "break_minutes": 0}]}),
 ("margin-markup-calculator", "calculate_margin_markup", {
   "round_price_to": 0.05,
   "items": [
     {"name": "House blend 12 oz bag", "cost": 6.80, "price": 15.00, "units": 420},
     {"name": "Single-origin Ethiopia 12 oz", "cost": 9.40, "target_margin_percent": 55, "units": 160},
     {"name": "Cold brew concentrate 32 oz", "cost": 4.15, "target_markup_percent": 180, "units": 240},
     {"name": "Ceramic mug", "cost": 5.25, "price": 14.00, "units": 75}]}),
 ("pdf-to-excel", "convert_pdf_to_excel", {
   "pdf_file": {"download_url": PDF, "file_id": "file_test_001", "mime_type": "application/pdf", "file_name": "northside-statement-oct-2026.pdf"}}),
]

async def main():
    failures = 0
    for slug, tool, args in CASES:
        print("=" * 78, f"\n{slug}  →  {tool}")
        async with Client(f"{BASE}/{slug}/mcp") as c:
            tools = (await c.list_tools()).tools
            t = tools[0]
            a = t.annotations
            print(f"tools listed: {[x.name for x in tools]} | title: {t.title!r} | hints: readOnly={a.read_only_hint} "
                  f"destructive={a.destructive_hint} openWorld={a.open_world_hint} | outputSchema: {bool(t.output_schema)}")
            res = await c.call_tool(tool, args)
            if res.is_error:
                failures += 1; print("ERROR:", res.content[0].text); continue
            out = res.structured_content
            print(json.dumps(out, indent=1))
            url = out.get("pdf_url") or out.get("spreadsheet_url")
            if url:
                r = httpx.get(url)
                kind = "PDF" if r.content[:4] == b"%PDF" else "XLSX" if r.content[:2] == b"PK" else "?"
                print(f"download: HTTP {r.status_code}, {len(r.content):,} bytes, {kind}")
                if kind == "?" or r.status_code != 200: failures += 1
                if kind == "XLSX":
                    from openpyxl import load_workbook
                    wb = load_workbook(io.BytesIO(r.content))
                    for ws in wb:
                        print(f"  sheet {ws.title!r}: {ws.max_row} rows x {ws.max_column} cols; last row: {[c.value for c in ws[ws.max_row]]}")
    print("=" * 78, f"\nFAILURES: {failures}")
    sys.exit(1 if failures else 0)

asyncio.run(main())
