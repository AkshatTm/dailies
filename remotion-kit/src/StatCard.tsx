import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { useClaim } from './ClaimsContext';
import { TIGHT, WEIGHT, useFonts } from './fonts';
import { countUpFrames, displayNumber, formatClaim } from './format';
import { useScale } from './scale';
import { useSceneFrames } from './sceneFrames';

export type StatCardProps = { claimId: string; label: string; showSource?: boolean };

export const StatCard: React.FC<StatCardProps> = ({ claimId, label, showSource = true }) => {
  const claim = useClaim(claimId);
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const durationInFrames = useSceneFrames();
  const { colors, radius } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  const settled = formatClaim(claim);
  // the part-way values keep the final number of decimals, so the digits do not jump
  const decimals = (displayNumber(claim)?.split('.')[1] ?? '').length;
  const progress = interpolate(frame, [0, countUpFrames(fps, durationInFrames)], [0, 1], {
    extrapolateRight: 'clamp',
  });
  const text =
    typeof claim.value === 'number' && progress < 1
      ? formatClaim({ value: claim.value * progress, display: { ...claim.display, decimals } })
      : settled;
  const size = Math.min(240 * s, (width * 0.88) / (Math.max(1, settled.length) * 0.62));
  return (
    <AbsoluteFill
      style={{ backgroundColor: colors.bg, justifyContent: 'center', alignItems: 'center', padding: 64 * s }}
    >
      <div
        style={{
          color: colors.accent,
          fontFamily: fonts.heading,
          fontSize: size,
          fontWeight: WEIGHT.title,
          letterSpacing: TIGHT,
          fontVariantNumeric: 'tabular-nums',
          whiteSpace: 'nowrap',
        }}
      >
        {text}
      </div>
      <div
        style={{ color: colors.fg, fontFamily: fonts.body, fontWeight: WEIGHT.label, fontSize: 52 * s, textAlign: 'center' }}
      >
        {label}
      </div>
      {showSource ? (
        <div
          style={{
            marginTop: 40 * s,
            padding: `${8 * s}px ${20 * s}px`,
            border: `${Math.max(1, 2 * s)}px solid ${colors.muted}`,
            borderRadius: radius * s,
            color: colors.muted,
            fontFamily: fonts.mono,
            fontWeight: WEIGHT.small,
            fontSize: 28 * s,
          }}
        >
          {claim.source.path}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
