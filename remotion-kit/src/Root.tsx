import React from 'react';
import { Composition, type CalculateMetadataFunction } from 'remotion';
import brand from '../../examples/sample/brand.json';
import claims from '../../examples/sample/claims.json';
import storyboard from '../../examples/sample/storyboard.json';
import { videoPropsSchema, type VideoProps } from './types';
import { Video } from './Video';

const FPS = 30;

// Studio opens with the sample project. Parsing here fails loudly if the sample drifts from the types.
const sample = videoPropsSchema.parse({ storyboard, claims, brand, mode: 'final' });

const calculateMetadata: CalculateMetadataFunction<VideoProps> = ({ props }) => {
  const fps = props.storyboard.fps ?? FPS;
  return { fps, durationInFrames: Math.round(props.storyboard.duration_s * fps) };
};

const COMPOSITIONS = [
  { id: 'Main-16x9', width: 1920, height: 1080, mode: 'final' },
  { id: 'Main-1x1', width: 1080, height: 1080, mode: 'final' },
  { id: 'Main-4x5', width: 1080, height: 1350, mode: 'final' },
  { id: 'Main-9x16', width: 1080, height: 1920, mode: 'final' },
  { id: 'Animatic', width: 960, height: 540, mode: 'animatic' },
] as const;

export const RemotionRoot: React.FC = () => (
  <>
    {COMPOSITIONS.map((c) => (
      <Composition
        key={c.id}
        id={c.id}
        component={Video}
        schema={videoPropsSchema}
        defaultProps={{ ...sample, mode: c.mode }}
        calculateMetadata={calculateMetadata}
        width={c.width}
        height={c.height}
        fps={FPS}
        durationInFrames={Math.round(sample.storyboard.duration_s * FPS)}
      />
    ))}
  </>
);
