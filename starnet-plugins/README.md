# StarNet ChatGPT plugins

Five free utility plugins for the ChatGPT Plugin Directory, each backed by its own MCP endpoint on one web app.

| Plugin | Tool | What it returns |
|---|---|---|
| Time Card Calculator | `calculate_timecard` | Hours, overtime, gross pay per person per week + Excel timesheet |
| Invoice Generator PDF | `create_invoice` | Totals, due date + PDF invoice |
| Margin & Markup Calculator | `calculate_margin_markup` | Margin %, markup %, price for a target + Excel price sheet |
| PDF to Excel Converter | `convert_pdf_to_excel` | .xlsx with one sheet per table (text PDFs only, no OCR) |
| Quote & Estimate Builder | `create_quote` | Totals, deposit, valid-until + PDF quote/estimate |

## Layout

- `server/` – the app (`app.py`), tools, `stats.py` (real-user numbers)
- `legal/` – draft privacy, terms and support pages (**need owner review**)
- `release/` – `config.json` (fill in), `plugins.py` (listing copy, review cases), `build_packages.py`, generated `packages/`
- `tests/` – end-to-end test and PDF fixture; `samples/` – outputs from the last test run
- `STATUS.md` – submission status of each plugin

## Run and test locally

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
(cd tests/fixtures && python -m http.server 8799 --bind 127.0.0.1 &)
(cd server && STARNET_ENV=test STARNET_ALLOW_LOCAL_FETCH=1 ../.venv/bin/uvicorn app:app --port 8787 &)
.venv/bin/python tests/run_tests.py
```

## Release steps (owner)

1. **Host it.** Deploy the `Dockerfile` to any host with HTTPS and a persistent `/data` volume. Set
   `STARNET_BASE_URL=https://<your-host>` and `STARNET_ENV=prod`.
2. **Finish the legal pages** in `legal/` (entity name, support email, governing law).
3. **Test in ChatGPT** before submitting: chatgpt.com/plugins → + → *Add custom MCP server* → URL
   `https://<your-host>/<slug>/mcp`, no authentication → *Create as a plugin*. Run every prompt in
   `release/packages/<slug>/GOLDEN_PROMPTS.md` in a new chat without @-mentioning the plugin and record the result.
4. **Record a demo video** per plugin and put the URLs, the host, the verified developer name, website and
   support email in `release/config.json`.
5. `python release/build_packages.py` → ZIPs in `release/dist/`.
6. **Submit** each ZIP at platform.openai.com/plugins (organization owner, verified identity, global data
   residency). During *MCPs*, set `OPENAI_APPS_CHALLENGE` to the token shown so
   `/.well-known/openai-apps-challenge` serves it. Submit for review; after approval press *Publish plugin*.
7. Update `STATUS.md` with the submission date and review outcome of each plugin.

## Measuring results

```bash
python server/stats.py --since <publish date>
```

- **started / completed / failed** – tool calls. **finished** – the run completed *and* the person opened the
  output file (or the run had no file). **inquiries / qualified** – submissions of the `/inquire` form linked from
  every result; qualified = valid email, a need of 40+ characters, and a timeline other than "Just exploring".
- Only `STARNET_ENV=prod` events on or after `--since` count. Test runs are tagged `test` and excluded. Use the
  publish date as `--since` so your own pre-launch checks and OpenAI's review traffic stay out.
- Limits: no accounts, so repeat users cannot be told apart, and link-preview fetches are filtered only by
  user-agent.
