import { useVideoConfig } from 'remotion';

// Every size in the kit is written for a 1080 px short side and multiplied by this.
export const useScale = (): number => {
  const { width, height } = useVideoConfig();
  return Math.min(width, height) / 1080;
};
