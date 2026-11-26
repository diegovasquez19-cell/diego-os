"""Build a realistic 2-page supplier statement PDF: one ruled table that continues
across pages, and one unruled aging summary."""
import sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, PageBreak

rows = [["Date", "Invoice", "Description", "Qty", "Unit Price", "Amount"]]
items = [("2026-10-01","INV-3381","Copper pipe 3/4 in x 10 ft",24,"18.40","441.60"),
("2026-10-01","INV-3381","PEX fittings assorted",150,"1.15","172.50"),
("2026-10-03","INV-3390","50 gal water heater",2,"1,249.00","2,498.00"),
("2026-10-03","INV-3390","Expansion tank 2 gal",2,"46.75","93.50"),
("2026-10-07","INV-3402","Ball valve 1 in brass",40,"14.20","568.00"),
("2026-10-08","CM-0117","Credit: returned valves",-6,"14.20","(85.20)"),
("2026-10-10","INV-3415","PVC cement 16 oz",12,"9.85","118.20"),
("2026-10-14","INV-3431","Tankless heater 199k BTU",1,"1,899.00","1,899.00"),
("2026-10-14","INV-3431","Vent kit stainless",1,"312.40","312.40"),
("2026-10-17","INV-3440","Sump pump 1/2 HP",3,"184.00","552.00"),
("2026-10-21","INV-3457","Drain snake 50 ft",2,"76.30","152.60"),
("2026-10-24","INV-3466","Solder lead-free 1 lb",10,"27.90","279.00"),
("2026-10-28","INV-3480","Pressure regulator 3/4 in",8,"61.25","490.00"),
("2026-10-30","INV-3492","Delivery fee",1,"45.00","45.00")]
rows += [list(map(str, r)) for r in items]
st = TableStyle([("GRID",(0,0),(-1,-1),0.5,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.lightgrey),
                 ("FONTSIZE",(0,0),(-1,-1),9),("ALIGN",(3,0),(-1,-1),"RIGHT")])
ss = getSampleStyleSheet()
doc = SimpleDocTemplate(sys.argv[1], pagesize=LETTER)
t1 = Table(rows[:9], repeatRows=1); t1.setStyle(st)
t2 = Table([rows[0]] + rows[9:], repeatRows=1); t2.setStyle(st)
aging = Table([["Aging bucket","Invoices","Balance"],["Current","6","3,948.20"],["1-30 days","3","2,646.10"],
               ["31-60 days","1","942.30"],["Total due","10","7,536.60"]], colWidths=[150,80,100])
aging.setStyle(TableStyle([("FONTSIZE",(0,0),(-1,-1),9),("ALIGN",(1,0),(-1,-1),"RIGHT")]))
doc.build([Paragraph("Northside Plumbing Supply — Account Statement", ss["Title"]),
           Paragraph("Customer: Rivera Plumbing LLC &nbsp;&nbsp; Account 40-2217 &nbsp;&nbsp; Period: October 2026", ss["Normal"]),
           Spacer(1,14), t1, PageBreak(), Paragraph("Statement (continued)", ss["Heading3"]), t2, Spacer(1,24),
           Paragraph("Aging summary", ss["Heading3"]), aging])
