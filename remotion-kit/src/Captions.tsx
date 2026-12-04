import React, { useMemo } from 'react';
import { parseSrt } from '@remotion/captions';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { WEIGHT, useFonts } from './fonts';
import { useScale } from './scale';

export type CaptionsProps = { srt: string };

export const Captions: React.FC<CaptionsProps> = ({ srt }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const { radius } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  const captions = useMemo(() => parseSrt({ input: srt }).captions, [srt]);
  const ms = (frame / fps) * 1000;
  const active = captions.find((c) => ms >= c.startMs && ms < c.endMs);
  if (!active) {
    return null;
  }
  return (
    <AbsoluteFill style={{ justifyContent: 'flex-end', alignItems: 'center', paddingBottom: height > width ? height * 0.07 : height * 0.045 }}>
      <div
        style={{
          maxWidth: '85%',
          padding: `${10 * s}px ${22 * s}px`,
          borderRadius: radius * s,
          backgroundColor: 'rgba(0, 0, 0, 0.7)',
          color: '#FFFFFF',
          fontFamily: fonts.body,
          fontWeight: WEIGHT.label,
          fontSize: 44 * s,
          lineHeight: 1.3,
          textAlign: 'center',
        }}
      >
        {active.text}
      </div>
    </AbsoluteFill>
  );
};
