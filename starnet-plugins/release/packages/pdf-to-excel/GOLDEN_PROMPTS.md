# Discovery test sheet: PDF to Excel Converter

Run each prompt in a NEW ChatGPT chat with the plugin installed and NOT @-mentioned. Record what happened.

| Type | Prompt | Expected | Tool called? (Y/N) | Notes |
|---|---|---|---|---|
| direct | Convert this PDF to Excel | calls `convert_pdf_to_excel` |  |  |
| direct | Pull the table out of this statement into a spreadsheet | calls `convert_pdf_to_excel` |  |  |
| direct | PDF to Excel, pages 2-4 only | calls `convert_pdf_to_excel` |  |  |
| indirect | get the numbers out of this file so I can add them up | calls `convert_pdf_to_excel` |  |  |
| indirect | can you make this statement editable in a sheet | calls `convert_pdf_to_excel` |  |  |
| indirect | I have a supplier price list as a pdf and need it in rows and columns | calls `convert_pdf_to_excel` |  |  |
| negative | Summarize the key points of this PDF report. | does NOT call it |  |  |
| negative | Convert this PDF to a Word document. | does NOT call it |  |  |
| negative | Merge these two PDFs into one file. | does NOT call it |  |  |

Positive cases need a PDF attachment: use tests/fixtures/northside-statement-oct-2026.pdf (hosted at a public URL) as file_attachment_urls.
