// TypeScript mirrors of schemas/*.schema.json plus the zod schema for composition input props.
import { z } from 'zod';

export const transitionType = z.enum(['cut', 'match-cut', 'zoom-into', 'whip-pan', 'wipe', 'fade']);

export const sceneSchema = z.object({
  id: z.string(),
  beat: z.string(),
  duration_s: z.number(),
  source: z.enum(['remotion', 'capture', 'ai', 'title']),
  component: z.string().optional(),
  props: z.record(z.string(), z.unknown()).optional(),
  capture: z
    .object({ tool: z.enum(['ultrademo', 'playwright-recording']), url: z.string(), actions: z.array(z.string()) })
    .optional(),
  ai: z
    .object({
      engine: z.enum(['colab', 'flow', 'none']),
      prompt: z.string(),
      keyframe_from: z.string().nullable(),
      seed: z.number().int().optional(),
      model_credit: z.string().optional(),
    })
    .optional(),
  title: z.object({ text: z.string(), style: z.string() }).optional(),
  vo: z.string().optional(),
  sfx: z.string().optional(),
  claims: z.array(z.string()),
  exempt_numbers: z.array(z.object({ value: z.union([z.number(), z.string()]), reason: z.string() })).optional(),
  transition_out: z.object({ type: transitionType, to: z.string().optional(), target: z.string().optional() }),
});

export const storyboardSchema = z.object({
  version: z.literal('1'),
  project: z.string(),
  duration_s: z.number(),
  fps: z.number().int().optional(),
  formats: z.array(z.enum(['16:9', '1:1', '4:5', '9:16'])),
  style: z.object({ mood: z.string(), brand: z.string() }),
  voiceover: z.object({
    mode: z.enum(['own', 'tts', 'none']),
    voice: z.string().optional(),
    model_credit: z.string().optional(),
  }),
  music: z
    .object({
      mode: z.enum(['none', 'library', 'generated']),
      path: z.string().optional(),
      model_credit: z.string().optional(),
    })
    .optional(),
  end_card: z.object({
    repo_url: z.string(),
    team: z.array(z.string()),
    cta: z.string(),
    disclaimer: z.string().optional(),
  }),
  scenes: z.array(sceneSchema),
});

export const claimSchema = z.object({
  id: z.string(),
  on_screen: z.string(),
  value: z.union([z.number(), z.string()]),
  source: z.object({
    path: z.string(),
    locator: z.union([
      z.object({ kind: z.literal('json-pointer'), value: z.string() }),
      z.object({ kind: z.literal('regex'), value: z.string() }),
      z.object({ kind: z.literal('line'), line: z.number().int(), expected: z.string() }),
    ]),
  }),
  match: z.union([
    z.object({ kind: z.literal('exact') }),
    z.object({ kind: z.literal('rounded'), decimals: z.number().int() }),
    z.object({ kind: z.literal('range'), min: z.number(), max: z.number() }),
  ]),
  display: z
    .object({
      scale: z.number().optional(),
      decimals: z.number().int().optional(),
      grouping: z.enum(['none', 'intl', 'indian']).optional(),
      prefix: z.string().optional(),
      suffix: z.string().optional(),
    })
    .optional(),
});

export const claimsSchema = z.object({ version: z.literal('1'), claims: z.array(claimSchema) });

export const brandSchema = z.object({
  version: z.literal('1'),
  colors: z.object({ bg: z.string(), fg: z.string(), accent: z.string(), muted: z.string() }),
  fonts: z.object({ heading: z.string(), body: z.string(), mono: z.string() }),
  radius: z.number(),
  logo: z.string().nullable(),
  fonts_override: z.boolean().optional(),
  sources: z.record(z.string(), z.unknown()),
});

const track = z.object({ src: z.string(), seconds: z.number().nullable() });

// Files render.py found in the workdir. Paths are relative to the public folder (the workdir).
export const assetsSchema = z.object({
  voiceover: z.record(z.string(), track),
  fullVoiceover: track.nullable(),
  music: z.string().nullable(),
  sfx: z.record(z.string(), z.string()),
  clips: z.record(z.string(), z.number()),
  duck: z.array(z.tuple([z.number(), z.number()])),
  credits: z.array(z.string()),
});

export const videoPropsSchema = z.object({
  assets: assetsSchema.optional(),
  storyboard: storyboardSchema,
  claims: claimsSchema,
  brand: brandSchema,
  mode: z.enum(['animatic', 'final']),
});

export type Assets = z.infer<typeof assetsSchema>;
export type Scene = z.infer<typeof sceneSchema>;
export type Storyboard = z.infer<typeof storyboardSchema>;
export type Claim = z.infer<typeof claimSchema>;
export type Claims = z.infer<typeof claimsSchema>;
export type Brand = z.infer<typeof brandSchema>;
export type VideoProps = z.infer<typeof videoPropsSchema>;

export type ManifestStatus = 'planned' | 'rendering' | 'done' | 'failed';
export type Manifest = {
  version: '1';
  storyboard_sha256: string;
  scenes: Record<
    string,
    {
      status: ManifestStatus;
      engine: 'remotion' | 'capture' | 'colab' | 'flow' | 'none';
      seed: number | null;
      model: string | null;
      output: string | null;
      cost: { cu: number; flow_credits: number };
      attempts: number;
      error: string | null;
      updated_at: string;
    }
  >;
  totals: { cu: number; flow_credits: number };
};
