// Same display rule as scripts/_common.py (value x scale, rounded half-up to `decimals`), using exact decimal
// arithmetic so 1.005 rounds to 1.01. Shared test vectors: tests/vectors/display.json.

export type Display = {
  scale?: number;
  decimals?: number;
  grouping?: 'none' | 'intl' | 'indian';
  prefix?: string;
  suffix?: string;
};

export type FormattableClaim = { value: number | string; display?: Display | null };

type Dec = { m: bigint; e: number }; // value = m * 10^e

const pow10 = (n: number): bigint => BigInt('1' + '0'.repeat(n));

const parse = (n: number): Dec => {
  const match = /^(-?)(\d+)(?:\.(\d+))?(?:e([+-]?\d+))?$/i.exec(String(n));
  if (!match) {
    throw new Error(`Not a finite number: ${n}`);
  }
  const [, sign, int, frac = '', exp = '0'] = match;
  const m = BigInt(int + frac);
  return { m: sign ? -m : m, e: Number(exp) - frac.length };
};

// Round half away from zero (Python's ROUND_HALF_UP) and render with exactly `decimals` places.
const toFixedHalfUp = (d: Dec, decimals: number): string => {
  const negative = d.m < BigInt(0);
  let m = negative ? -d.m : d.m;
  const shift = d.e + decimals;
  if (shift >= 0) {
    m = m * pow10(shift);
  } else {
    const div = pow10(-shift);
    const rest = m % div;
    m = m / div + (rest * BigInt(2) >= div ? BigInt(1) : BigInt(0));
  }
  let digits = m.toString().padStart(decimals + 1, '0');
  if (decimals > 0) {
    digits = `${digits.slice(0, -decimals)}.${digits.slice(-decimals)}`;
  }
  return negative && m !== BigInt(0) ? `-${digits}` : digits;
};

// The count-up must settle early in the scene, so a short scene never leaves a part-way number on screen:
// at most 1.5 s, and never more than 40% of the scene.
export const countUpFrames = (fps: number, sceneFrames: number): number =>
  Math.max(1, Math.min(Math.round(fps * 1.5), Math.floor(sceneFrames * 0.4)));

// With no display.decimals, show value x scale exactly: strip trailing zeros of the product.
const exactDecimals = (d: Dec): number => {
  let { m, e } = d;
  while (e < 0 && m % BigInt(10) === BigInt(0)) {
    m = m / BigInt(10);
    e += 1;
  }
  return Math.max(0, -e);
};

// Thousands separators: intl 296,770 or indian 2,96,770. Mirrors group_digits in scripts/_common.py.
export const groupDigits = (fixed: string, grouping: Display['grouping']): string => {
  if (grouping !== 'intl' && grouping !== 'indian') {
    return fixed;
  }
  const match = /^(-?)(\d+)(\.\d+)?$/.exec(fixed);
  if (!match || match[2].length <= 3) {
    return fixed;
  }
  const [, sign, whole, frac = ''] = match;
  const size = grouping === 'intl' ? 3 : 2;
  let head = whole.slice(0, -3);
  const parts = [whole.slice(-3)];
  while (head.length > size) {
    parts.unshift(head.slice(-size));
    head = head.slice(0, -size);
  }
  parts.unshift(head);
  return `${sign}${parts.join(',')}${frac}`;
};

// The plain number (no grouping), as the validator compares it.
export const displayNumber = (claim: FormattableClaim): string | null => {
  if (typeof claim.value !== 'number') {
    return null;
  }
  const a = parse(claim.value);
  const b = parse(claim.display?.scale ?? 1);
  const product = { m: a.m * b.m, e: a.e + b.e };
  return toFixedHalfUp(product, claim.display?.decimals ?? exactDecimals(product));
};

export const formatClaim = (claim: FormattableClaim): string => {
  const prefix = claim.display?.prefix ?? '';
  const suffix = claim.display?.suffix ?? '';
  const n = displayNumber(claim);
  return `${prefix}${n === null ? claim.value : groupDigits(n, claim.display?.grouping)}${suffix}`;
};
