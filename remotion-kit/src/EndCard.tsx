import React from 'react';
import { AbsoluteFill } from 'remotion';
import { useBrand } from './BrandContext';

export type EndCardProps = { repoUrl: string; team: string[]; cta?: string; credits: string[] };

export const EndCard: React.FC<EndCardProps> = ({ repoUrl, team, cta, credits }) => {
  const { colors, fonts } = useBrand();
  return (
    <AbsoluteFill
      style={{
        backgroundColor: colors.bg,
        justifyContent: 'center',
        alignItems: 'center',
        gap: 24,
        padding: '8%',
        textAlign: 'center',
        fontFamily: fonts.body,
        color: colors.fg,
      }}
    >
      {cta ? <div style={{ fontFamily: fonts.heading, fontSize: 64 }}>{cta}</div> : null}
      <div style={{ fontFamily: fonts.mono, fontSize: 36, color: colors.accent }}>{repoUrl}</div>
      <div style={{ fontSize: 28 }}>{team.join(' · ')}</div>
      {credits.length > 0 ? (
        <div style={{ fontSize: 22, color: colors.muted }}>AI shots made with: {credits.join(', ')}</div>
      ) : null}
    </AbsoluteFill>
  );
};
