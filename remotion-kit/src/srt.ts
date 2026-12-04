// Same cue rule as build_srt in scripts/render.py. Shared test vectors: tests/vectors/srt.json.

export type SrtScene = { duration_s: number; vo?: string };

const pad = (n: number, width = 2): string => {
  const s = String(n);
  return s.length >= width ? s : '0'.repeat(width - s.length) + s;
};

const srtTime = (seconds: number): string => {
  const ms = Math.round(seconds * 1000);
  return `${pad(Math.floor(ms / 3600000))}:${pad(Math.floor(ms / 60000) % 60)}:${pad(Math.floor(ms / 1000) % 60)},${pad(ms % 1000, 3)}`;
};

// One cue per scene with a `vo` line: scene start to scene end minus 0.2 s.
export const buildSrt = (scenes: SrtScene[]): string => {
  let start = 0;
  const cues: string[] = [];
  for (const scene of scenes) {
    if (scene.vo) {
      cues.push(`${cues.length + 1}\n${srtTime(start)} --> ${srtTime(start + scene.duration_s - 0.2)}\n${scene.vo}\n`);
    }
    start += scene.duration_s;
  }
  return cues.join('\n');
};
