import React from 'react';
import { AbsoluteFill, Freeze, OffthreadVideo, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { IllustrationTag } from './IllustrationTag';

// Transitions are applied by the scene wrapper in Video.tsx. `seconds` is the clip length, if known:
// a clip shorter than its scene holds its last frame. Clips are muted; Video.tsx owns the mix.
export type ClipSlotProps = { src: string; fit?: 'cover' | 'contain'; illustration?: boolean; seconds?: number };

export const ClipSlot: React.FC<ClipSlotProps> = ({ src, fit = 'cover', illustration = false, seconds }) => {
  const { colors } = useBrand();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const last = seconds ? Math.max(0, Math.floor(seconds * fps) - 1) : null;
  const video = <OffthreadVideo src={src} muted style={{ width: '100%', height: '100%', objectFit: fit }} />;
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg }}>
      {last !== null && frame > last ? <Freeze frame={last}>{video}</Freeze> : video}
      {illustration ? <IllustrationTag /> : null}
    </AbsoluteFill>
  );
};
