# Discovery test sheet: Margin & Markup Calculator

Run each prompt in a NEW ChatGPT chat with the plugin installed and NOT @-mentioned. Record what happened.

| Type | Prompt | Expected | Tool called? (Y/N) | Notes |
|---|---|---|---|---|
| direct | Profit margin calculator: cost $12, price $20 | calls `calculate_margin_markup` |  |  |
| direct | What should I charge for a 40% margin on a $7.50 cost? | calls `calculate_margin_markup` |  |  |
| direct | Markup calculator for my price list | calls `calculate_margin_markup` |  |  |
| indirect | I pay $4 a unit and sell at $10, am I making enough? | calls `calculate_margin_markup` |  |  |
| indirect | what's the difference between what I pay and charge as a percent, cost 30 price 45 | calls `calculate_margin_markup` |  |  |
| indirect | how do I price something that costs me 18 so I make 35% | calls `calculate_margin_markup` |  |  |
| negative | How much margin do I need to buy 100 shares of a $50 stock at 50% initial margin? | does NOT call it |  |  |
| negative | What will my net income be after self-employment tax on $80,000? | does NOT call it |  |  |
| negative | Why do restaurants have lower margins than software companies? | does NOT call it |  |  |
