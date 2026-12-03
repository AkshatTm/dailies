# Dossier

## Project
- Name: tidewatch
- Description: Ship signals to port alerts
- Languages: none detected
- Licence: MIT
- Git remote: none

## README summary
- Title: Tidewatch
- Intro: Tidewatch turns raw ship position signals into clear port alerts.
- Results: Evaluated on the Florida case: see eval_results/summary.json.
- Demo: Live demo

## Demo URL
https://tidewatch.example.com

## Metrics
- eval_results/summary.json keys: scene_accuracy, ais, latency_ms

## Decision records
- docs/adr/0001-use-sqlite.md: Use SQLite for the track store

## Citable facts
| path | locator kind | locator | value |
| --- | --- | --- | --- |
| eval_results/summary.json | json-pointer | `/scene_accuracy` | 0.942 |
| eval_results/summary.json | json-pointer | `/ais/vessels_in_window` | 38 |
| eval_results/summary.json | json-pointer | `/latency_ms/p50` | 112 |
| eval_results/summary.json | json-pointer | `/latency_ms/p95` | 240 |
| README.md | regex | `It\s+merges\s+(\d+(?:\.\d+)?)\s+data\s+feeds` | 12 |
