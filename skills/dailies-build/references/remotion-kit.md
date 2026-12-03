# Remotion kit (untested until v0.2)

The kit lives in `${CLAUDE_PLUGIN_ROOT}/remotion-kit/`. In v0.1 only `npm run typecheck` and `npm run test:format` are verified; nothing has been rendered. Install once with `npm ci` inside that folder (Node 20).

## Compositions

`Main-16x9` (1920x1080), `Main-1x1` (1080x1080), `Main-4x5` (1080x1350), `Main-9x16` (1080x1920) and `Animatic` (960x540). Input props are `{storyboard, claims, brand, mode}`; `mode` is `animatic` or `final`. Duration is `duration_s x fps`; 30 fps.

## Clips

Capture and AI clips are read from `media/<scene-id>.mp4` under Remotion's public folder, so add `--public-dir=<repo>/.dailies/<slug>` to final renders.

## Commands (run in `remotion-kit/`)

Animatic:
```
npx remotion render src/index.ts Animatic out/animatic.mp4 --props=<props.json>
```
where `props.json` is `{"storyboard": <storyboard.json>, "claims": <claims.json>, "brand": <brand.json>, "mode": "animatic"}`. Write it into `.dailies/<slug>/out/`.

Final, one command per format, for example 16:9:
```
npx remotion render src/index.ts Main-16x9 out/final-16x9.mp4 --props=<props.json>
```
`remotion studio` opens Studio with the sample project for previewing. Use the installed `remotion-best-practices` and `remotion-render` skills for render flags; check `remotion-license` before a company uses the output.

## Components

| Component | Props |
| --- | --- |
| Flowchart | `nodes: string[]`, `edges?: [number, number][]`, `focus?: string` |
| StatCard | `claimId`, `label`, `showSource?` (default true) |
| KineticTitle | `text`, `style?: "type" or "scramble" or "fade-up"` |
| ClipSlot | `src`, `fit?: "cover" or "contain"`, `illustration?` |
| IllustrationTag | `text?` (default "Illustration") |
| Captions | `srt` |
| EndCard | `repoUrl`, `team`, `cta?`, `credits` |
| Placeholder | `beat`, `sceneId` |

No component accepts a raw number to display. `ClipSlot` shows `IllustrationTag` automatically when `illustration` is true. `EndCard.credits` is built from every `ai.model_credit`. Colours and fonts come from `brand.json`. `useClaim(id)` throws `Missing claim <id>`, so an unverified number can never render.
