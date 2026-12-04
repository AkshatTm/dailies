import React from 'react';
import { AbsoluteFill } from 'remotion';
import { useBrand } from './BrandContext';
import { WEIGHT, useFonts } from './fonts';
import { useScale } from './scale';

export type PlaceholderProps = { beat: string; sceneId: string };

export const Placeholder: React.FC<PlaceholderProps> = ({ beat, sceneId }) => {
  const { colors, radius } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg, padding: `${64 * s}px ${64 * s}px ${180 * s}px` }}>
      <div
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: '#3A3F47',
          borderRadius: radius * s,
          color: '#FFFFFF',
          fontFamily: fonts.body,
          fontWeight: WEIGHT.label,
          fontSize: 48 * s,
          textAlign: 'center',
          padding: 48 * s,
          gap: 24 * s,
        }}
      >
        <div style={{ fontFamily: fonts.mono, opacity: 0.7 }}>{sceneId}</div>
        <div>{beat}</div>
      </div>
    </AbsoluteFill>
  );
};
