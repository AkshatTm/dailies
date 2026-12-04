import React from 'react';
import { AbsoluteFill, Img, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { useScale } from './scale';
import { useSceneFrames } from './sceneFrames';

export type ScreenshotProps = { src: string; pan?: 'none' | 'in' | 'left' | 'right'; fit?: 'contain' | 'cover' };

// A slow move over the whole scene: scale 1.0 to 1.06.
const transform = (pan: ScreenshotProps['pan'], p: number): string => {
  if (pan === 'none') {
    return 'none';
  }
  if (pan === 'left' || pan === 'right') {
    const shift = interpolate(p, [0, 1], [-2.5, 2.5]) * (pan === 'right' ? -1 : 1);
    return `scale(1.06) translateX(${shift}%)`;
  }
  return `scale(${1 + 0.06 * p})`;
};

export const Screenshot: React.FC<ScreenshotProps> = ({ src, pan = 'in', fit }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const durationInFrames = useSceneFrames();
  const { colors, radius } = useBrand();
  const s = useScale();
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  // A landscape page shrunk into a portrait frame cannot be read. Unless the storyboard chose a fit, portrait
  // frames use a tall window and sweep across the page instead.
  const sweep = fit === undefined && height > width;
  const travel = interpolate(progress, [0.1, 0.9], [0, 100], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const x = pan === 'none' ? 0 : pan === 'left' ? 100 - travel : travel;
  // the wider bottom margin keeps captions off the picture
  return (
    <AbsoluteFill
      style={{
        backgroundColor: colors.bg,
        justifyContent: 'center',
        padding: `${48 * s}px ${48 * s}px ${180 * s}px`,
      }}
    >
      <div style={{ width: '100%', height: sweep ? '72%' : '100%', overflow: 'hidden', borderRadius: radius * s }}>
        <Img
          src={src}
          style={{
            width: '100%',
            height: '100%',
            objectFit: sweep ? 'cover' : (fit ?? 'contain'),
            objectPosition: sweep ? `${x}% 0%` : '50% 50%',
            transform: sweep ? 'none' : transform(pan, progress),
          }}
        />
      </div>
    </AbsoluteFill>
  );
};
