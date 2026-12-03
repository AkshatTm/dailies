Great project! I read the dossier and kept to the Citable facts table. Here is a 60 second plan.

A few choices I made: I open on the name, put the vessel count early, and I did not invent any numbers.

### storyboard.json

```json
{
  "version": "1",
  "project": "Tidewatch",
  "duration_s": 60,
  "fps": 30,
  "formats": ["16:9", "9:16"],
  "style": { "mood": "calm, technical, confident", "brand": "brand.json" },
  "voiceover": { "mode": "own" },
  "music": { "mode": "none" },
  "end_card": { "repo_url": "github.com/example/tidewatch", "team": ["Sample Team"], "cta": "Star the repo" },
  "scenes": [
    { "id": "s01", "beat": "Cold open: the project name", "duration_s": 5, "source": "title",
      "title": { "text": "Tidewatch", "style": "type" }, "vo": "Meet Tidewatch.", "claims": [],
      "transition_out": { "type": "cut" } },
    { "id": "s02", "beat": "How signals become alerts", "duration_s": 8, "source": "remotion", "component": "Flowchart",
      "props": { "nodes": ["Ship signals", "Tracker", "Scorer", "Alerts"], "focus": "Scorer" },
      "vo": "Twelve feeds become a single clear picture.", "claims": ["c04"],
      "transition_out": { "type": "zoom-into", "target": "Scorer" } },
    { "id": "s03", "beat": "Vessels tracked in the Florida window", "duration_s": 7, "source": "remotion", "component": "StatCard",
      "props": { "claimId": "c01", "label": "vessels in the area" },
      "vo": "Thirty-eight vessels tracked in a single window.", "claims": ["c01"],
      "transition_out": { "type": "cut" } },
    { "id": "s04", "beat": "Dashboard walkthrough", "duration_s": 5, "source": "capture",
      "capture": { "tool": "playwright-recording", "url": "https://tidewatch.example.com", "actions": ["wait 2s", "click Alerts tab"] },
      "claims": [], "transition_out": { "type": "cut" } },
    { "id": "s05", "beat": "Mood shot: harbour at dusk", "duration_s": 4, "source": "ai",
      "ai": { "engine": "none", "prompt": "Harbour at dusk, slow pan", "keyframe_from": null },
      "claims": [], "transition_out": { "type": "fade" } },
    { "id": "s06", "beat": "Scene accuracy", "duration_s": 8, "source": "remotion", "component": "StatCard",
      "props": { "claimId": "c02", "label": "scene accuracy" },
      "vo": "Scene accuracy reaches 94.2 percent.", "claims": ["c02"],
      "transition_out": { "type": "cut" } },
    { "id": "s07", "beat": "Median latency", "duration_s": 7, "source": "remotion", "component": "StatCard",
      "props": { "claimId": "c03", "label": "median latency", "showSource": true },
      "vo": "Alerts arrive in 112 milliseconds.", "claims": ["c03"],
      "transition_out": { "type": "wipe" } },
    { "id": "s08", "beat": "Design choice: one SQLite file", "duration_s": 6, "source": "remotion", "component": "KineticTitle",
      "props": { "text": "One file. No server.", "style": "fade-up" },
      "vo": "One file, no server.", "claims": [],
      "exempt_numbers": [{ "value": 1, "reason": "'One file' is a figure of speech, not a measurement" }],
      "transition_out": { "type": "cut" } },
    { "id": "s09", "beat": "End card with repo link", "duration_s": 10, "source": "remotion", "component": "EndCard",
      "props": { "repoUrl": "github.com/example/tidewatch", "team": ["Sample Team"], "cta": "Star the repo", "credits": [] },
      "claims": [], "transition_out": { "type": "fade" } }
  ]
}
```

### claims.json

```json
{
  "version": "1",
  "claims": [
    {
      "id": "c01",
      "on_screen": "38 vessels in the area",
      "value": 38,
      "source": { "path": "eval_results/summary.json", "locator": { "kind": "json-pointer", "value": "/ais/vessels_in_window" } },
      "match": { "kind": "exact" }
    },
    {
      "id": "c02",
      "on_screen": "94.2% scene accuracy",
      "value": 0.942,
      "source": { "path": "eval_results/summary.json", "locator": { "kind": "json-pointer", "value": "/scene_accuracy" } },
      "match": { "kind": "rounded", "decimals": 3 },
      "display": { "scale": 100, "decimals": 1, "suffix": "%" }
    },
    {
      "id": "c03",
      "on_screen": "112 ms median latency",
      "value": 112,
      "source": { "path": "eval_results/summary.json", "locator": { "kind": "json-pointer", "value": "/latency_ms/p50" } },
      "match": { "kind": "exact" },
      "display": { "suffix": " ms" }
    },
    {
      "id": "c04",
      "on_screen": "12 data feeds",
      "value": 12,
      "source": { "path": "README.md", "locator": { "kind": "regex", "value": "merges (\\d+) data feeds" } },
      "match": { "kind": "exact" }
    }
  ]
}
```

**Note:** `s08` says "One file", which is a figure of speech, so I exempted that number with a reason. Tell me if you want a shorter 9:16 cut.
