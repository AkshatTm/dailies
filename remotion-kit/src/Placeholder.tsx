import React from 'react';
import { AbsoluteFill } from 'remotion';
import { useBrand } from './BrandContext';

export type PlaceholderProps = { beat: string; sceneId: string };

export const Placeholder: React.FC<PlaceholderProps> = ({ beat, sceneId }) => {
  const { colors, fonts, radius } = useBrand();
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg, padding: '6%' }}>
      <div
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: '#3A3F47',
          borderRadius: radius,
          color: '#FFFFFF',
          fontFamily: fonts.body,
          fontSize: 32,
          textAlign: 'center',
          padding: 24,
        }}
      >
        <div style={{ fontFamily: fonts.mono, opacity: 0.7 }}>{sceneId}</div>
        <div>{beat}</div>
      </div>
    </AbsoluteFill>
  );
};
