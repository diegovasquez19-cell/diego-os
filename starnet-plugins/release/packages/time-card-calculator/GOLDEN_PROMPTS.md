# Discovery test sheet: Time Card Calculator

Run each prompt in a NEW ChatGPT chat with the plugin installed and NOT @-mentioned. Record what happened.

| Type | Prompt | Expected | Tool called? (Y/N) | Notes |
|---|---|---|---|---|
| direct | Time card calculator: Mon 8:00-4:30, Tue 8:15-5:00, 30 min lunch | calls `calculate_timecard` |  |  |
| direct | How many hours did I work this week with overtime after 40? | calls `calculate_timecard` |  |  |
| direct | Calculate timesheet hours and pay at $22/hour | calls `calculate_timecard` |  |  |
| indirect | I worked 8:30 to 5 every day this week with a half hour lunch, what's my total | calls `calculate_timecard` |  |  |
| indirect | figure out my crew's overtime from these punch times | calls `calculate_timecard` |  |  |
| indirect | clocked in 6:58 clocked out 3:12, how long is that minus a 45 min break | calls `calculate_timecard` |  |  |
| negative | How much federal income tax will be withheld from a $1,500 paycheck? | does NOT call it |  |  |
| negative | How many days are there between March 3 and June 19? | does NOT call it |  |  |
| negative | Is my employer allowed to make me work through lunch in Ohio? | does NOT call it |  |  |
