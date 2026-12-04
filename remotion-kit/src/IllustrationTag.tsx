import React from 'react';
import { useBrand } from './BrandContext';
import { WEIGHT, useFonts } from './fonts';
import { useScale } from './scale';

export type IllustrationTagProps = { text?: string };

export const IllustrationTag: React.FC<IllustrationTagProps> = ({ text = 'Illustration' }) => {
  const { radius } = useBrand();
  const fonts = useFonts();
  const s = useScale();
  return (
    <div
      style={{
        position: 'absolute',
        top: 32 * s,
        right: 32 * s,
        padding: `${8 * s}px ${18 * s}px`,
        borderRadius: radius * s,
        backgroundColor: 'rgba(0, 0, 0, 0.65)',
        color: '#FFFFFF',
        fontFamily: fonts.body,
        fontWeight: WEIGHT.label,
        fontSize: 30 * s,
      }}
    >
      {text}
    </div>
  );
};
