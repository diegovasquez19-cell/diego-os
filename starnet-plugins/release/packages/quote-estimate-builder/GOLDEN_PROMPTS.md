# Discovery test sheet: Quote & Estimate Builder

Run each prompt in a NEW ChatGPT chat with the plugin installed and NOT @-mentioned. Record what happened.

| Type | Prompt | Expected | Tool called? (Y/N) | Notes |
|---|---|---|---|---|
| direct | Make an estimate for a bathroom remodel with a 40% deposit | calls `create_quote` |  |  |
| direct | Create a quote for 3 line items valid for 30 days | calls `create_quote` |  |  |
| direct | Job estimate template for a fence installation | calls `create_quote` |  |  |
| indirect | A customer asked what it would cost to redo their deck, I need to give them something official | calls `create_quote` |  |  |
| indirect | how do I write up pricing for a job before I start | calls `create_quote` |  |  |
| indirect | need a bid for cleaning 3 offices at $200 each | calls `create_quote` |  |  |
| negative | Send a bill to my client for the work I completed last week. | does NOT call it |  |  |
| negative | How much do plumbers usually charge per hour in Texas? | does NOT call it |  |  |
| negative | Write a two-page proposal explaining why our agency is the best fit. | does NOT call it |  |  |
