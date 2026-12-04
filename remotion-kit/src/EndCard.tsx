import React from 'react';
import { AbsoluteFill } from 'remotion';
import { useBrand } from './BrandContext';
import { TIGHT, WEIGHT, useFonts } from './fonts';
import { useScale } from './scale';

export type EndCardProps = { repoUrl: string; team: string[]; cta?: string; disclaimer?: string; credits: string[] };

export const EndCard: React.FC<EndCardProps> = ({ repoUrl, team, cta, disclaimer, credits }) => {
  const { colors } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  return (
    <AbsoluteFill
      style={{
        backgroundColor: colors.bg,
        justifyContent: 'center',
        alignItems: 'center',
        gap: 28 * s,
        padding: `${64 * s}px ${64 * s}px ${180 * s}px`,
        textAlign: 'center',
        fontFamily: fonts.body,
        color: colors.fg,
        overflowWrap: 'anywhere',
      }}
    >
      {cta ? (
        <div style={{ fontFamily: fonts.heading, fontWeight: WEIGHT.title, letterSpacing: TIGHT, fontSize: 80 * s }}>
          {cta}
        </div>
      ) : null}
      {disclaimer ? <div style={{ fontWeight: WEIGHT.label, fontSize: 40 * s }}>{disclaimer}</div> : null}
      <div style={{ fontFamily: fonts.mono, fontWeight: WEIGHT.label, fontSize: 40 * s, color: colors.accent }}>
        {repoUrl}
      </div>
      <div style={{ fontWeight: WEIGHT.small, fontSize: 34 * s }}>{team.join(' · ')}</div>
      {credits.length > 0 ? (
        <div style={{ fontWeight: WEIGHT.small, fontSize: 28 * s, color: colors.muted }}>{credits.join(' · ')}</div>
      ) : null}
    </AbsoluteFill>
  );
};
