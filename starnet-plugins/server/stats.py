"""Real-user numbers per plugin, from the event log.

Counts only env == "prod" events on or after --since (set it to the publish date so
the owner's own pre-launch checks and OpenAI's review traffic stay out). Test runs
are tagged env == "test" by the server and never counted.

  python stats.py --since 2026-12-01 [--data-dir PATH] [--json]
"""
import argparse, json, os, sys
from collections import defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--since", default="0000")
ap.add_argument("--data-dir", default=os.environ.get("STARNET_DATA_DIR", str(Path(__file__).resolve().parent.parent / "data")))
ap.add_argument("--json", action="store_true")
a = ap.parse_args()

PLUGINS = ["time-card-calculator", "invoice-generator", "margin-markup-calculator", "pdf-to-excel", "quote-estimate-builder"]
rows = {p: defaultdict(set) for p in PLUGINS}
excluded = defaultdict(int)
path = Path(a.data_dir) / "events.jsonl"
for line in path.read_text().splitlines() if path.exists() else []:
    e = json.loads(line)
    if e.get("env") != "prod":
        excluded["test/non-prod"] += 1; continue
    if e["ts"] < a.since:
        excluded["before --since"] += 1; continue
    if e["plugin"] not in rows or (e["event"] == "file_downloaded" and e.get("bot")):
        excluded["bot download / unknown"] += 1; continue
    key = e["event"] + ("_qualified" if e["event"] == "inquiry_submitted" and e.get("qualified") else "")
    rows[e["plugin"]][key].add(e["run_id"] + ("" if e["event"].startswith(("tool_", "file_")) else e["ts"]))
    if key.endswith("_qualified"):
        rows[e["plugin"]]["inquiry_submitted"].add(e["run_id"] + e["ts"])
    if e["event"] == "tool_completed" and e.get("has_file") is False:
        rows[e["plugin"]]["no_file_runs"].add(e["run_id"])

out = {}
for p in PLUGINS:
    r = rows[p]
    # Finished = the tool returned a result AND the person opened the output file
    # (or the run had no file to open, e.g. a single-item margin calculation).
    finished = (r["tool_completed"] & r["file_downloaded"]) | (r["tool_completed"] & r["no_file_runs"])
    out[p] = {"started": len(r["tool_called"]), "completed": len(r["tool_completed"]), "failed": len(r["tool_failed"]),
              "finished_by_user": len(finished), "inquiries": len(r["inquiry_submitted"]),
              "qualified_inquiries": len(r["inquiry_submitted_qualified"])}
if a.json:
    print(json.dumps({"since": a.since, "plugins": out, "excluded_events": dict(excluded)}, indent=1)); sys.exit()
print(f"Real-user usage since {a.since}  (source: {path})")
print(f"{'plugin':28}{'started':>9}{'completed':>11}{'failed':>8}{'finished':>10}{'inquiries':>11}{'qualified':>11}")
for p, v in out.items():
    print(f"{p:28}{v['started']:>9}{v['completed']:>11}{v['failed']:>8}{v['finished_by_user']:>10}{v['inquiries']:>11}{v['qualified_inquiries']:>11}")
print("excluded events:", dict(excluded) or "none")
