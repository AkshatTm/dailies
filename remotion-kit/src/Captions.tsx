import React, { useMemo } from 'react';
import { parseSrt } from '@remotion/captions';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';

export type CaptionsProps = { srt: string };

export const Captions: React.FC<CaptionsProps> = ({ srt }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { fonts, radius } = useBrand();
  const captions = useMemo(() => parseSrt({ input: srt }).captions, [srt]);
  const ms = (frame / fps) * 1000;
  const active = captions.find((c) => ms >= c.startMs && ms < c.endMs);
  if (!active) {
    return null;
  }
  return (
    <AbsoluteFill style={{ justifyContent: 'flex-end', alignItems: 'center', paddingBottom: '6%' }}>
      <div
        style={{
          maxWidth: '85%',
          padding: '8px 18px',
          borderRadius: radius,
          backgroundColor: 'rgba(0, 0, 0, 0.7)',
          color: '#FFFFFF',
          fontFamily: fonts.body,
          fontSize: 32,
          textAlign: 'center',
        }}
      >
        {active.text}
      </div>
    </AbsoluteFill>
  );
};
