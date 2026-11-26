"""Generate the five plugin packages (portable Agent Plugins layout) from config.json + plugins.py.

  release/packages/<slug>/plugin.json, mcp.json, assets/logo.svg     always written
  release/packages/<slug>/GOLDEN_PROMPTS.md                          discovery test sheet (not zipped)
  release/dist/<slug>-<version>.zip                                  only when config.json has no REPLACE_ values
"""
import json, sys, zipfile
from pathlib import Path
from plugins import PLUGINS

HERE = Path(__file__).resolve().parent
cfg = json.loads((HERE / "config.json").read_text())
missing = sorted({k if not isinstance(v, dict) else f"{k}.{kk}" for k, v in cfg.items() if k != "_comment"
                  for kk, vv in (v.items() if isinstance(v, dict) else [(k, v)]) if isinstance(vv, str) and vv.startswith("REPLACE_")})
ready = not missing
base = cfg["base_url"].rstrip("/")
LIMITS = {"displayName": 30, "shortDescription": 30, "longDescription": 4000, "developerName": 80}

for slug, p in PLUGINS.items():
    out = HERE / "packages" / slug
    (out / "assets").mkdir(parents=True, exist_ok=True)
    interface = {
        "displayName": p["display"], "shortDescription": p["short"], "longDescription": p["long"],
        "developerName": cfg["developer_name"], "category": p["category"], "capabilities": p["capabilities"],
        "websiteURL": cfg["website_url"], "supportURL": f"{base}/support", "privacyPolicyURL": f"{base}/privacy",
        "termsOfServiceURL": f"{base}/terms", "defaultPrompt": p["prompts"], "brandColor": p["color"],
        "logo": "./assets/logo.svg", "composerIcon": "./assets/logo.svg",
    }
    for field, limit in LIMITS.items():
        assert len(interface[field]) <= limit or interface[field].startswith("REPLACE_"), f"{slug}.{field} > {limit} chars"
    assert len(p["prompts"]) <= 3 and all(len(x) <= 128 for x in p["prompts"]), f"{slug} defaultPrompt"
    assert len(p["capabilities"]) <= 20 and all(len(x) <= 120 for x in p["capabilities"])
    assert len(p["keywords"]) <= 25 and len(p["positive"]) == 5 and len(p["negative"]) == 3
    manifest = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": f"starnet-{slug}", "version": cfg["version"], "description": p["long"],
        "author": {"name": cfg["developer_name"], "email": cfg["author_email"], "url": cfg["website_url"]},
        "homepage": cfg["website_url"], "keywords": p["keywords"],
        "extensions": {"com.openai": {
            "interface": interface,
            "review": {"test_cases": {"positive": p["positive"], "negative": p["negative"]},
                       "demo_recording_url": cfg["demo_recording_urls"][slug], "commerce": False},
            "publication": {"countries": cfg["countries"], "release_notes": "Initial release."},
        }},
    }
    (out / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    (out / "mcp.json").write_text(json.dumps({
        "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
        "mcpServers": {slug: {"type": "streamable-http", "url": f"{base}/{slug}/mcp",
                              "extensions": {"com.openai": {"auth": {"type": "none"}}}}},
    }, indent=2) + "\n")
    size = 150 if len(p["glyph"]) == 1 else 92
    (out / "assets" / "logo.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
        f'<rect width="256" height="256" rx="56" fill="{p["color"]}"/>'
        f'<text x="128" y="128" dy=".36em" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" '
        f'font-weight="700" font-size="{size}" fill="#fff">{p["glyph"]}</text></svg>\n')
    g = [f"# Discovery test sheet: {p['display']}", "",
         "Run each prompt in a NEW ChatGPT chat with the plugin installed and NOT @-mentioned. Record what happened.", "",
         "| Type | Prompt | Expected | Tool called? (Y/N) | Notes |", "|---|---|---|---|---|"]
    g += [f"| direct | {x} | calls `{p['tool']}` |  |  |" for x in p["prompts"]]
    g += [f"| indirect | {x} | calls `{p['tool']}` |  |  |" for x in p["golden_indirect"]]
    g += [f"| negative | {x['prompt']} | does NOT call it |  |  |" for x in p["negative"]]
    if p.get("attachments_note"):
        g += ["", p["attachments_note"]]
    (out / "GOLDEN_PROMPTS.md").write_text("\n".join(g) + "\n")
    if ready:
        dist = HERE / "dist"; dist.mkdir(exist_ok=True)
        with zipfile.ZipFile(dist / f"starnet-{slug}-{cfg['version']}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in ("plugin.json", "mcp.json", "assets/logo.svg"):
                z.write(out / f, f)
    print(f"{slug}: package written" + (", ZIP built" if ready else ""))

if not ready:
    print("\nNOT READY TO SUBMIT. No ZIPs built. Fill these in release/config.json:")
    for m in missing: print("  -", m)
    sys.exit(2)
