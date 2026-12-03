import React from 'react';
import { AbsoluteFill, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { BrandProvider } from './BrandContext';
import { Captions, type CaptionsProps } from './Captions';
import { ClaimsProvider } from './ClaimsContext';
import { ClipSlot } from './ClipSlot';
import { EndCard, type EndCardProps } from './EndCard';
import { Flowchart, type FlowchartProps } from './Flowchart';
import { IllustrationTag, type IllustrationTagProps } from './IllustrationTag';
import { KineticTitle, type KineticTitleProps } from './KineticTitle';
import { Placeholder, type PlaceholderProps } from './Placeholder';
import { StatCard, type StatCardProps } from './StatCard';
import { transitions } from './transitions';
import type { Scene, Storyboard, VideoProps } from './types';

export const modelCredits = (storyboard: Storyboard): string[] =>
  Array.from(new Set(storyboard.scenes.map((s) => s.ai?.model_credit).filter((c): c is string => Boolean(c))));

const srtTime = (seconds: number): string => {
  const ms = Math.round(seconds * 1000);
  const pad = (n: number, width = 2) => String(n).padStart(width, '0');
  return `${pad(Math.floor(ms / 3600000))}:${pad(Math.floor(ms / 60000) % 60)}:${pad(Math.floor(ms / 1000) % 60)},${pad(ms % 1000, 3)}`;
};

// One cue per scene with a `vo` line: scene start to scene end minus 0.2 s.
export const buildSrt = (scenes: Scene[]): string => {
  let start = 0;
  const cues: string[] = [];
  for (const scene of scenes) {
    if (scene.vo) {
      cues.push(`${cues.length + 1}\n${srtTime(start)} --> ${srtTime(start + scene.duration_s - 0.2)}\n${scene.vo}\n`);
    }
    start += scene.duration_s;
  }
  return cues.join('\n');
};

// Clips live at <public-dir>/media/<scene-id>.mp4 (render with --public-dir=.dailies/<slug>).
const clip = (scene: Scene) => staticFile(`media/${scene.id}.mp4`);

const SceneContent: React.FC<{ scene: Scene; storyboard: Storyboard; mode: VideoProps['mode'] }> = ({
  scene,
  storyboard,
  mode,
}) => {
  if (scene.source === 'title' && scene.title) {
    return <KineticTitle text={scene.title.text} style={scene.title.style as KineticTitleProps['style']} />;
  }
  if (mode === 'animatic') {
    return <Placeholder beat={scene.beat} sceneId={scene.id} />;
  }
  if (scene.source === 'capture') {
    return <ClipSlot src={clip(scene)} fit="contain" />;
  }
  if (scene.source === 'ai') {
    return scene.ai?.engine === 'none' ? <KineticTitle text={scene.beat} /> : <ClipSlot src={clip(scene)} illustration />;
  }
  // props were validated by validate.py against the component name
  const props = (scene.props ?? {}) as unknown;
  switch (scene.component) {
    case 'Flowchart':
      return <Flowchart {...(props as FlowchartProps)} />;
    case 'StatCard':
      return <StatCard {...(props as StatCardProps)} />;
    case 'KineticTitle':
      return <KineticTitle {...(props as KineticTitleProps)} />;
    case 'ClipSlot':
      return <ClipSlot {...(props as React.ComponentProps<typeof ClipSlot>)} />;
    case 'IllustrationTag':
      return <IllustrationTag {...(props as IllustrationTagProps)} />;
    case 'Captions':
      return <Captions {...(props as CaptionsProps)} />;
    case 'EndCard':
      return <EndCard {...(props as EndCardProps)} credits={modelCredits(storyboard)} />;
    case 'Placeholder':
      return <Placeholder {...(props as PlaceholderProps)} />;
    default:
      throw new Error(`Unknown component ${scene.component} in scene ${scene.id}`);
  }
};

const TRANSITION_S = 0.3;

const Transitioned: React.FC<{
  enterType: string;
  exitType: string;
  frames: number;
  children: React.ReactNode;
}> = ({ enterType, exitType, frames, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const window = Math.max(1, Math.round(fps * TRANSITION_S));
  let style: React.CSSProperties = {};
  if (frame < window) {
    style = transitions[enterType].enter(interpolate(frame, [0, window], [0, 1]));
  } else if (frame >= frames - window) {
    style = transitions[exitType].exit(interpolate(frame, [frames - window, frames], [0, 1]));
  }
  return <AbsoluteFill style={style}>{children}</AbsoluteFill>;
};

export const Video: React.FC<VideoProps> = ({ storyboard, claims, brand, mode }) => {
  const { fps } = useVideoConfig();
  let elapsed = 0;
  return (
    <BrandProvider brand={brand}>
      <ClaimsProvider claims={claims}>
        <AbsoluteFill style={{ backgroundColor: brand.colors.bg }}>
          {storyboard.scenes.map((scene, i) => {
            // round cumulative times so rounding errors never add up
            const from = Math.round(elapsed * fps);
            elapsed += scene.duration_s;
            const frames = Math.round(elapsed * fps) - from;
            return (
              <Sequence key={scene.id} name={scene.id} from={from} durationInFrames={frames}>
                <Transitioned
                  enterType={i > 0 ? storyboard.scenes[i - 1].transition_out.type : 'cut'}
                  exitType={scene.transition_out.type}
                  frames={frames}
                >
                  <SceneContent scene={scene} storyboard={storyboard} mode={mode} />
                </Transitioned>
              </Sequence>
            );
          })}
          <Captions srt={buildSrt(storyboard.scenes)} />
        </AbsoluteFill>
      </ClaimsProvider>
    </BrandProvider>
  );
};
