import React from 'react';
import { AbsoluteFill, OffthreadVideo } from 'remotion';
import { useBrand } from './BrandContext';
import { IllustrationTag } from './IllustrationTag';

// Transitions are applied by the scene wrapper in Video.tsx.
export type ClipSlotProps = { src: string; fit?: 'cover' | 'contain'; illustration?: boolean };

export const ClipSlot: React.FC<ClipSlotProps> = ({ src, fit = 'cover', illustration = false }) => {
  const { colors } = useBrand();
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg }}>
      <OffthreadVideo src={src} style={{ width: '100%', height: '100%', objectFit: fit }} />
      {illustration ? <IllustrationTag /> : null}
    </AbsoluteFill>
  );
};
