# Remotion kit

The kit source is in `${CLAUDE_PLUGIN_ROOT}/remotion-kit/`. `render.py setup` copies it to a user cache (`%LOCALAPPDATA%\dailies\kit\<version>\` on Windows, `~/.dailies/kit/<version>/` elsewhere) and installs it there with Node 20 or newer. Nothing is ever written into the plugin folder.

## Rendering

Always use `render.py` (see the commands in the skill). It re-runs the gate, writes `out/props.json`, checks that every needed file exists, and passes absolute paths with the workdir as Remotion's public folder. Outputs: `out/animatic.mp4`, `out/<slug>-16x9.mp4` (also `-1x1`, `-4x5`, `-9x16`), `out/<slug>.srt`, and stills by the name given.

## Compositions

`Main-16x9` (1920x1080), `Main-1x1` (1080x1080), `Main-4x5` (1080x1350), `Main-9x16` (1080x1920) and `Animatic` (960x540). Duration is `duration_s x fps`; 30 fps.

## Components

| Component | Props |
| --- | --- |
| Flowchart | `nodes: string[]`, `edges?: [number, number][]`, `focus?: string` |
| StatCard | `claimId`, `label`, `showSource?` (default true) |
| KineticTitle | `text`, `style?: "type" or "scramble" or "fade-up"` |
| Screenshot | `src` (repo image path), `pan?: "in" or "left" or "right" or "none"`, `fit?: "contain" or "cover"`. With no `fit`, portrait frames sweep across a wide page |
| ClipSlot | `src` (relative to the workdir), `fit?`, `illustration?`; a short clip holds its last frame, and clips are muted |
| IllustrationTag | `text?` (default "Illustration") |
| Captions | `srt` |
| EndCard | `repoUrl`, `team`, `cta?`; disclaimer and credits come from the storyboard and the audio files |
| Placeholder | `beat`, `sceneId` |

No component accepts a raw number to display. `useClaim(id)` throws `Missing claim <id>`, so an unverified number can never render. `StatCard` counts up for at most 1.5 s and 40% of its scene.

## Look

Inter everywhere (bundled, SIL OFL), with weight and size for hierarchy; `brand.json` colours are used, and its fonts only when `fonts_override` is true. All sizes scale with the shorter side of the frame.

## Mix

Voiceover 1.0; music 0.25, ducked to 0.08 under speech, 1 s fade out; sound effects 0.5.

## Licence

Remotion is free for individuals; some companies need a paid licence. Run `remotion-license` before a company uses the output.
