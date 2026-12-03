import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { useClaim } from './ClaimsContext';
import { countUpFrames, formatClaim } from './format';

export type StatCardProps = { claimId: string; label: string; showSource?: boolean };

export const StatCard: React.FC<StatCardProps> = ({ claimId, label, showSource = true }) => {
  const claim = useClaim(claimId);
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig(); // inside a Sequence: the scene length
  const { colors, fonts, radius } = useBrand();
  const progress = interpolate(frame, [0, countUpFrames(fps, durationInFrames)], [0, 1], { extrapolateRight: 'clamp' });
  // counts up from 0; the settled frame is exactly formatClaim(claim)
  const text =
    typeof claim.value === 'number' && progress < 1
      ? formatClaim({ value: claim.value * progress, display: claim.display })
      : formatClaim(claim);
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg, justifyContent: 'center', alignItems: 'center' }}>
      <div style={{ color: colors.accent, fontFamily: fonts.heading, fontSize: 160, fontWeight: 700 }}>{text}</div>
      <div style={{ color: colors.fg, fontFamily: fonts.body, fontSize: 44 }}>{label}</div>
      {showSource ? (
        <div
          style={{
            marginTop: 32,
            padding: '6px 16px',
            border: `1px solid ${colors.muted}`,
            borderRadius: radius,
            color: colors.muted,
            fontFamily: fonts.mono,
            fontSize: 24,
          }}
        >
          {claim.source.path}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
