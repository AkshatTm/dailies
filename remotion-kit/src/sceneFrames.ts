import { createContext, useContext } from 'react';
import { useVideoConfig } from 'remotion';

// The length of the current scene. useVideoConfig() reports the whole video's duration even inside a <Sequence>,
// so Video.tsx provides the scene length and components read it here.
export const SceneFramesContext = createContext<number | null>(null);

export const useSceneFrames = (): number => {
  const scene = useContext(SceneFramesContext);
  const { durationInFrames } = useVideoConfig();
  return scene ?? durationInFrames;
};
