import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';
import { WEIGHT, useFonts } from './fonts';
import { useScale } from './scale';
import { useSceneFrames } from './sceneFrames';

export type FlowchartProps = { nodes: string[]; edges?: [number, number][]; focus?: string };

export const Flowchart: React.FC<FlowchartProps> = ({ nodes, edges, focus }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const durationInFrames = useSceneFrames();
  const { colors, radius } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  const links: [number, number][] = edges ?? nodes.slice(1).map((_, i) => [i, i + 1]);
  const vertical = height > width;
  const point = (i: number) => {
    const t = (i + 0.5) / nodes.length;
    // the vertical chain stops above the caption area
    return vertical ? { x: width / 2, y: height * 0.82 * t } : { x: width * t, y: height / 2 };
  };
  const zoom = focus
    ? interpolate(frame, [durationInFrames * 0.6, durationInFrames], [1, 1.5], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 1;
  // as the camera closes in, the other nodes fade so a box cut by the frame edge reads as background
  const faded = 1 - (zoom - 1) * 1.7;
  const focusIndex = focus ? nodes.indexOf(focus) : -1;
  const origin = focusIndex >= 0 ? point(focusIndex) : { x: width / 2, y: height / 2 };
  const appear = (i: number) =>
    interpolate(frame, [i * fps * 0.3, i * fps * 0.3 + fps * 0.4], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  const boxWidth = Math.min(420 * s, (vertical ? width * 0.8 : width / nodes.length) * 0.85);
  const boxHeight = 128 * s;
  return (
    <AbsoluteFill style={{ backgroundColor: colors.bg }}>
      <AbsoluteFill style={{ transform: `scale(${zoom})`, transformOrigin: `${origin.x}px ${origin.y}px` }}>
        <svg width={width} height={height}>
          {links.map(([a, b]) => (
            <line
              key={`${a}-${b}`}
              x1={point(a).x}
              y1={point(a).y}
              x2={point(b).x}
              y2={point(b).y}
              stroke={colors.muted}
              strokeWidth={4 * s}
              opacity={appear(b) * faded}
            />
          ))}
        </svg>
        {nodes.map((node, i) => (
          <div
            key={node}
            style={{
              position: 'absolute',
              left: point(i).x - boxWidth / 2,
              top: point(i).y - boxHeight / 2,
              width: boxWidth,
              height: boxHeight,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              textAlign: 'center',
              backgroundColor: colors.bg,
              border: `${3 * s}px solid ${node === focus ? colors.accent : colors.muted}`,
              borderRadius: radius * s,
              color: colors.fg,
              fontFamily: fonts.body,
              fontWeight: WEIGHT.label,
              fontSize: 34 * s,
              opacity: appear(i) * (node === focus ? 1 : faded),
            }}
          >
            {node}
          </div>
        ))}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
