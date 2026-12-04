import React from 'react';
import { AbsoluteFill, interpolate, random, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { TIGHT, WEIGHT, useFonts } from './fonts';
import { useScale } from './scale';

export type KineticTitleProps = { text: string; style?: 'type' | 'scramble' | 'fade-up' };

const GLYPHS = 'ABCDEFGHJKLMNPQRSTUVWXYZ#%&*';

export const KineticTitle: React.FC<KineticTitleProps> = ({ text, style = 'fade-up' }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { colors } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  const progress = interpolate(frame, [0, fps], [0, 1], { extrapolateRight: 'clamp' });
  const shown = Math.round(progress * text.length);
  let content = text;
  if (style === 'type') {
    content = text.slice(0, shown);
  } else if (style === 'scramble') {
    // letters only, never digits, so a scrambled frame cannot show a number
    content = Array.from(text)
      .map((ch, i) =>
        i < shown || ch === ' ' ? ch : GLYPHS[Math.floor(random(`${text}-${i}-${frame}`) * GLYPHS.length)],
      )
      .join('');
  }
  return (
    <AbsoluteFill
      style={{ backgroundColor: colors.bg, justifyContent: 'center', alignItems: 'center', padding: 96 * s }}
    >
      <h1
        style={{
          color: colors.fg,
          fontFamily: fonts.heading,
          fontWeight: WEIGHT.title,
          letterSpacing: TIGHT,
          fontSize: 96 * s,
          lineHeight: 1.15,
          margin: 0,
          textAlign: 'center',
          opacity: style === 'fade-up' ? progress : 1,
          transform: style === 'fade-up' ? `translateY(${(1 - progress) * 40 * s}px)` : undefined,
        }}
      >
        {content}
      </h1>
    </AbsoluteFill>
  );
};
