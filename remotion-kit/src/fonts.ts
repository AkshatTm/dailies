import { cancelRender, continueRender, delayRender, staticFile } from 'remotion';
import { useBrand } from './BrandContext';

// One family everywhere; hierarchy comes from size and weight only. Inter is bundled (SIL OFL, see
// public/fonts/OFL.txt) so a render never needs the network.
export const STACK = 'Inter, system-ui, -apple-system, sans-serif';
export const WEIGHT = { title: 700, label: 500, small: 400 } as const;
export const TIGHT = '-0.025em';

let started = false;

export const loadInter = (): void => {
  if (started || typeof document === 'undefined') {
    return;
  }
  started = true;
  const handle = delayRender('Loading Inter');
  const face = new FontFace('Inter', `url(${staticFile('fonts/inter.woff2')}) format('woff2')`, {
    weight: '100 900',
  });
  face
    .load()
    .then((loaded) => {
      (document.fonts as unknown as { add: (f: FontFace) => void }).add(loaded);
      continueRender(handle);
    })
    .catch((err) => cancelRender(err));
};

// brand.json fonts are used only when brand.fonts_override is true.
export const useFonts = (): { heading: string; body: string; mono: string } => {
  const brand = useBrand();
  return brand.fonts_override ? brand.fonts : { heading: STACK, body: STACK, mono: STACK };
};
