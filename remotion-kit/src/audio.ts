// The mix: voiceover 1.0, music 0.25 ducked to 0.08 under speech, effects 0.5, 1 s music fade out.
export const VOLUME = { voice: 1, music: 0.25, ducked: 0.08, sfx: 0.5 } as const;
const RAMP_S = 0.25;
const FADE_OUT_S = 1;

export const musicVolume = (seconds: number, totalSeconds: number, duck: [number, number][]): number => {
  let ducking = 0; // 0 = full music, 1 = fully ducked
  for (const [from, to] of duck) {
    const gap = seconds < from ? from - seconds : seconds > to ? seconds - to : 0;
    ducking = Math.max(ducking, 1 - gap / RAMP_S);
  }
  const level = VOLUME.music - (VOLUME.music - VOLUME.ducked) * Math.max(0, Math.min(1, ducking));
  const fade = Math.max(0, Math.min(1, (totalSeconds - seconds) / FADE_OUT_S));
  return level * fade;
};
