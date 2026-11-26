# Discovery test sheet: Invoice Generator PDF

Run each prompt in a NEW ChatGPT chat with the plugin installed and NOT @-mentioned. Record what happened.

| Type | Prompt | Expected | Tool called? (Y/N) | Notes |
|---|---|---|---|---|
| direct | Create an invoice for 12 hours of consulting at $95/hour | calls `create_invoice` |  |  |
| direct | Make an invoice for my client with 8.25% sales tax, Net 15 | calls `create_invoice` |  |  |
| direct | Invoice generator: bill Acme Co for 3 items | calls `create_invoice` |  |  |
| indirect | I finished a job for a client, how do I bill them? | calls `create_invoice` |  |  |
| indirect | Need something to send my customer so they pay me $600 for the photo shoot | calls `create_invoice` |  |  |
| indirect | can you make me a bill for 3 hrs tutoring at $40 | calls `create_invoice` |  |  |
| negative | What does Net 30 mean on an invoice? | does NOT call it |  |  |
| negative | Write up an estimate for a kitchen remodel I haven't started yet. | does NOT call it |  |  |
| negative | Explain the difference between accrual and cash accounting. | does NOT call it |  |  |
