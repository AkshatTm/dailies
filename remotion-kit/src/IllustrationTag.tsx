import React from 'react';
import { useBrand } from './BrandContext';

export type IllustrationTagProps = { text?: string };

export const IllustrationTag: React.FC<IllustrationTagProps> = ({ text = 'Illustration' }) => {
  const { fonts, radius } = useBrand();
  return (
    <div
      style={{
        position: 'absolute',
        top: 24,
        right: 24,
        padding: '6px 14px',
        borderRadius: radius,
        backgroundColor: 'rgba(0, 0, 0, 0.65)',
        color: '#FFFFFF',
        fontFamily: fonts.body,
        fontSize: 24,
      }}
    >
      {text}
    </div>
  );
};
