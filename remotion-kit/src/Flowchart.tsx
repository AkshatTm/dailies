import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useBrand } from './BrandContext';

export type FlowchartProps = { nodes: string[]; edges?: [number, number][]; focus?: string };

export const Flowchart: React.FC<FlowchartProps> = ({ nodes, edges, focus }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const { colors, fonts, radius } = useBrand();
  const links: [number, number][] = edges ?? nodes.slice(1).map((_, i) => [i, i + 1]);
  const vertical = height > width;
  const point = (i: number) => {
    const t = (i + 0.5) / nodes.length;
    return vertical ? { x: width / 2, y: height * t } : { x: width * t, y: height / 2 };
  };
  const zoom = focus
    ? interpolate(frame, [durationInFrames * 0.6, durationInFrames], [1, 1.5], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 1;
  const focusIndex = focus ? nodes.indexOf(focus) : -1;
  const origin = focusIndex >= 0 ? point(focusIndex) : { x: width / 2, y: height / 2 };
  const appear = (i: number) =>
    interpolate(frame, [i * fps * 0.3, i * fps * 0.3 + fps * 0.4], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  const boxWidth = Math.min(280, (vertical ? width * 0.6 : width / nodes.length) * 0.85);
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
              strokeWidth={4}
              opacity={appear(b)}
            />
          ))}
        </svg>
        {nodes.map((node, i) => (
          <div
            key={node}
            style={{
              position: 'absolute',
              left: point(i).x - boxWidth / 2,
              top: point(i).y - 40,
              width: boxWidth,
              height: 80,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              textAlign: 'center',
              backgroundColor: colors.bg,
              border: `3px solid ${node === focus ? colors.accent : colors.muted}`,
              borderRadius: radius,
              color: colors.fg,
              fontFamily: fonts.body,
              fontSize: 28,
              opacity: appear(i),
            }}
          >
            {node}
          </div>
        ))}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
