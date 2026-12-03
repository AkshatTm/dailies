import type React from 'react';

type Transition = {
  // progress runs 0 -> 1 across the entering or exiting window
  enter: (progress: number) => React.CSSProperties;
  exit: (progress: number) => React.CSSProperties;
};

const none = (): React.CSSProperties => ({});

export const transitions: Record<string, Transition> = {
  cut: { enter: none, exit: none },
  'match-cut': { enter: none, exit: none },
  fade: { enter: (p) => ({ opacity: p }), exit: (p) => ({ opacity: 1 - p }) },
  'zoom-into': {
    enter: (p) => ({ transform: `scale(${0.9 + 0.1 * p})` }),
    exit: (p) => ({ transform: `scale(${1 + 0.3 * p})`, opacity: 1 - p }),
  },
  'whip-pan': {
    enter: (p) => ({ transform: `translateX(${(1 - p) * 100}%)` }),
    exit: (p) => ({ transform: `translateX(${-p * 100}%)` }),
  },
  wipe: {
    enter: (p) => ({ clipPath: `inset(0 ${(1 - p) * 100}% 0 0)` }),
    exit: (p) => ({ clipPath: `inset(0 0 0 ${p * 100}%)` }),
  },
};
