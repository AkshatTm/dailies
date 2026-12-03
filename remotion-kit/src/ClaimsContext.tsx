import React, { createContext, useContext } from 'react';
import type { Claim, Claims } from './types';

const ClaimsContext = createContext<Claim[]>([]);

export const ClaimsProvider: React.FC<{ claims: Claims; children: React.ReactNode }> = ({ claims, children }) => (
  <ClaimsContext.Provider value={claims.claims}>{children}</ClaimsContext.Provider>
);

// A render can never show an unverified number: an unknown id stops it.
export const useClaim = (id: string): Claim => {
  const claim = useContext(ClaimsContext).find((c) => c.id === id);
  if (!claim) {
    throw new Error(`Missing claim ${id}`);
  }
  return claim;
};
