import path from "node:path";
import { afterEach, expect, it, vi } from "vitest";
import { loadSatellite } from "@/lib/data/satellite";

afterEach(() => vi.unstubAllEnvs());

it("omits unmeasured projects and rejects a reused ID", async () => {
  expect(await loadSatellite(1, ["A"])).toBeNull();
  vi.stubEnv("IMPACTO_DATA_DIR", path.resolve("public/data"));
  expect(await loadSatellite(1, ["A"])).toBeNull();
});

it.each([[1, "BOE-A-2019-11702"], [4, "BOE-A-2022-8050"], [7, "BOE-A-2022-8441"]] as const)(
  "loads the traceable satellite comparison for project %i", async (id, boe) => {
    vi.stubEnv("IMPACTO_DATA_DIR", path.resolve("public/data"));
    const data = (await loadSatellite(id, [boe]))!;
    const { before, after, change } = data.spring;
    expect(change.adjusted).toBeCloseTo(after.site - before.site - (after.control - before.control), 6);
    expect(data.monthly.find((row) => row.month === "2021-04")?.ndvi).toBeNull();
    expect(data.monthly.every((row) => !!row.ndvi === !!row.scenes.length)).toBe(true);
  },
);
