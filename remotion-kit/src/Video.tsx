import React from 'react';
import { AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { VOLUME, musicVolume } from './audio';
import { BrandProvider } from './BrandContext';
import { Captions, type CaptionsProps } from './Captions';
import { ClaimsProvider } from './ClaimsContext';
import { ClipSlot } from './ClipSlot';
import { EndCard, type EndCardProps } from './EndCard';
import { Flowchart, type FlowchartProps } from './Flowchart';
import { loadInter } from './fonts';
import { IllustrationTag, type IllustrationTagProps } from './IllustrationTag';
import { KineticTitle, type KineticTitleProps } from './KineticTitle';
import { Placeholder, type PlaceholderProps } from './Placeholder';
import { SceneFramesContext } from './sceneFrames';
import { buildSrt } from './srt';
import { Screenshot, type ScreenshotProps } from './Screenshot';
import { StatCard, type StatCardProps } from './StatCard';
import { transitions } from './transitions';
import type { Assets, Scene, Storyboard, VideoProps } from './types';

export const modelCredits = (storyboard: Storyboard): string[] =>
  Array.from(new Set(storyboard.scenes.map((s) => s.ai?.model_credit).filter((c): c is string => Boolean(c))));

// Clips live at <public-dir>/media/<scene-id>.mp4 (render with --public-dir=.dailies/<slug>).
const clip = (scene: Scene) => staticFile(`media/${scene.id}.mp4`);

loadInter();

const NO_ASSETS: Assets = {
  voiceover: {},
  fullVoiceover: null,
  music: null,
  sfx: {},
  clips: {},
  duck: [],
  credits: [],
};

const SceneContent: React.FC<{
  scene: Scene;
  storyboard: Storyboard;
  mode: VideoProps['mode'];
  assets: Assets;
}> = ({ scene, storyboard, mode, assets }) => {
  const seconds = assets.clips[scene.id];
  if (scene.source === 'title' && scene.title) {
    return <KineticTitle text={scene.title.text} style={scene.title.style as KineticTitleProps['style']} />;
  }
  if (mode === 'animatic') {
    return <Placeholder beat={scene.beat} sceneId={scene.id} />;
  }
  if (scene.source === 'capture') {
    return <ClipSlot src={clip(scene)} fit="contain" seconds={seconds} />;
  }
  if (scene.source === 'ai') {
    return scene.ai?.engine === 'none' ? <KineticTitle text={scene.beat} /> : <ClipSlot src={clip(scene)} illustration seconds={seconds} />;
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
    {
      const slot = props as React.ComponentProps<typeof ClipSlot>;
      return <ClipSlot {...slot} src={staticFile(slot.src)} seconds={seconds} />; // src is relative to the workdir
    }
    case 'IllustrationTag':
      return <IllustrationTag {...(props as IllustrationTagProps)} />;
    case 'Captions':
      return <Captions {...(props as CaptionsProps)} />;
    case 'EndCard': {
      const shots = modelCredits(storyboard);
      return (
        <EndCard
          {...(props as EndCardProps)}
          disclaimer={storyboard.end_card.disclaimer}
          credits={[...(shots.length ? [`AI shots: ${shots.join(', ')}`] : []), ...assets.credits]}
        />
      );
    }
    case 'Screenshot': {
      const shot = props as ScreenshotProps;
      return <Screenshot {...shot} src={staticFile(shot.src)} />; // render.py copied it into the workdir
    }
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

export const Video: React.FC<VideoProps> = ({ storyboard, claims, brand, mode, assets = NO_ASSETS }) => {
  const { fps, durationInFrames } = useVideoConfig();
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
                <SceneFramesContext.Provider value={frames}>
                  <Transitioned
                    enterType={i > 0 ? storyboard.scenes[i - 1].transition_out.type : 'cut'}
                    exitType={scene.transition_out.type}
                    frames={frames}
                  >
                    <SceneContent scene={scene} storyboard={storyboard} mode={mode} assets={assets} />
                  </Transitioned>
                </SceneFramesContext.Provider>
                {assets.voiceover[scene.id] ? (
                  <Audio src={staticFile(assets.voiceover[scene.id].src)} volume={VOLUME.voice} />
                ) : null}
                {assets.sfx[scene.id] ? <Audio src={staticFile(assets.sfx[scene.id])} volume={VOLUME.sfx} /> : null}
              </Sequence>
            );
          })}
          <Captions srt={buildSrt(storyboard.scenes)} />
          {assets.fullVoiceover ? <Audio src={staticFile(assets.fullVoiceover.src)} volume={VOLUME.voice} /> : null}
          {assets.music ? (
            <Audio
              src={staticFile(assets.music)}
              loop
              loopVolumeCurveBehavior="extend"
              volume={(frame) => musicVolume(frame / fps, durationInFrames / fps, assets.duck)}
            />
          ) : null}
        </AbsoluteFill>
      </ClaimsProvider>
    </BrandProvider>
  );
};
