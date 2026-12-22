import "server-only";
import { readFile } from "node:fs/promises";
import { z } from "zod";
import { dataFile } from "./paths";

const values = z.object({ site: z.number(), control: z.number() });
const comparison = z.object({
  years: z.tuple([z.int(), z.int()]),
  months: z.array(z.int()),
  before: values,
  after: values,
  change: values.extend({ adjusted: z.number(), inner_adjusted: z.number() }),
});
const period = z.object({
  years: z.array(z.int()).min(2),
  median: values.extend({ matched: z.number() }),
  median_absolute_gap: z.object({ control: z.number(), matched: z.number() }),
});
const history = z.object({
  agriculture: z.object({ code: z.union([z.literal(211), z.literal(212)]), ring_pct: z.number().min(0).max(100) }),
  annual: z.array(z.object({
    year: z.int(),
    phase: z.enum(["before", "transition", "after"]),
    missing_months: z.array(z.int().min(3).max(5)),
    ndvi: values.extend({ matched: z.number() }).nullable(),
    rain_mm: z.number().nonnegative(),
    previous_rain_mm: z.number().nonnegative(),
    temperature_c: z.number(),
  })),
  before: period,
  after: period,
  change: values.extend({ matched: z.number(), adjusted: z.number(), adjusted_matched: z.number() }),
  matched_pair: z.object({ change: z.object({ adjusted: z.number() }) }),
  gaps: z.object({
    before_range: z.tuple([z.number(), z.number()]),
    below: z.int().nonnegative(), within: z.int().nonnegative(), above: z.int().nonnegative(),
  }),
  leave_one_out: z.array(z.object({ year: z.int(), adjusted_matched: z.number() })).min(4),
});
const schema = z.object({
  project_id: z.int(),
  boe: z.string(),
  name: z.string(),
  area_ha: z.number(),
  hectares: z.number(),
  image: z.object({
    width: z.int().positive(), height: z.int().positive(), pixel_m: z.literal(10),
    outline: z.array(z.array(z.tuple([z.number(), z.number()]))),
  }),
  visual_checks: z.tuple([z.string(), z.string(), z.string()]),
  spring: comparison,
  pretrend: comparison,
  pooled: comparison,
  history,
  monthly: z.array(z.object({
    month: z.string().regex(/^\d{4}-\d{2}$/),
    ndvi: values.nullable(),
    scenes: z.array(z.object({ date: z.iso.date() })),
  })),
});

export type Satellite = z.infer<typeof schema>;

export async function loadSatellite(id: number, sources: string[]): Promise<Satellite | null> {
  let text: string;
  try {
    text = await readFile(dataFile(`satellite/${id}.json`), "utf8");
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw error;
  }
  const data = schema.parse(JSON.parse(text));
  // Weekly regrouping can reuse a numeric ID. Verify the original BOE decision too.
  return data.project_id === id && sources.includes(data.boe) ? data : null;
}
