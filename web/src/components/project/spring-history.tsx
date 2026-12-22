import type { Satellite } from "@/lib/data/satellite";
import { formatNumber } from "@/lib/format";
import { ndvi, signedNdvi } from "./ndvi";
import shared from "./satellite.module.css";
import styles from "./spring-history.module.css";

type History = Satellite["history"];
const phases = [
  ["before", "Antes de las obras"],
  ["transition", "Transición · fuera del cálculo"],
  ["after", "Con paneles visibles"],
] as const;

function SeasonalTable({ annual }: Pick<History, "annual">) {
  const scale = Math.max(...annual.flatMap((r) => [r.rain_mm, r.previous_rain_mm]), 1);
  return (
    <table className={styles.calendar}>
      <caption>Verdor y tiempo por primavera</caption>
      <thead>
        <tr>
          <th rowSpan={2} scope="col">Año</th>
          <th colSpan={2} scope="colgroup">NDVI</th>
          <th colSpan={2} scope="colgroup">Lluvia (mm)</th>
          <th scope="col">°C</th>
        </tr>
        <tr>
          <th scope="col">Planta</th><th scope="col">Campo</th>
          <th scope="col">Previa</th><th scope="col">Mar–may</th><th scope="col">Media</th>
        </tr>
      </thead>
      {phases.map(([phase, label]) => (
        <tbody key={phase}>
          <tr className={styles.phase}><th colSpan={6} scope="rowgroup">{label}</th></tr>
          {annual.filter((r) => r.phase === phase).map((r) => (
            <tr key={r.year}>
              <th scope="row">{r.year}</th>
              {r.ndvi ? (
                <>
                  <td>{ndvi(r.ndvi.site)}</td><td>{ndvi(r.ndvi.matched)}</td>
                </>
              ) : (
                <td colSpan={2} className={styles.gap}>
                  Sin dato<span className="visually-hidden"> por falta de tomas válidas en {r.missing_months.map((m) => ["marzo", "abril", "mayo"][m - 3]).join(", ")}</span>
                </td>
              )}
              {[r.previous_rain_mm, r.rain_mm].map((rain, i) => (
                <td key={i}>
                  {formatNumber(rain, 1)}
                  <span className={styles.rain} aria-hidden="true"><span style={{ width: `${100 * rain / scale}%` }} /></span>
                </td>
              ))}
              <td>{formatNumber(r.temperature_c, 1)}</td>
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  );
}

const list = new Intl.ListFormat("es-ES");
const landName = (code: number) => (code === 211 ? "secano" : "regadío");
const reversalsOf = ({ leave_one_out, change }: History) =>
  leave_one_out.filter((r) => r.adjusted_matched * change.adjusted_matched < 0);

/** The multi-year result, set against how much the plots already differed from nearby fields. */
export function SpringSummary({ data }: { data: Satellite }) {
  const { history } = data;
  const { gaps, change, after } = history;
  const delta = change.adjusted_matched;
  const total = after.years.length;
  const unclear = reversalsOf(history).length > 0 || gaps.within * 2 >= total;
  const placed = [
    [gaps.below, "por debajo"], [gaps.within, "dentro"], [gaps.above, "por encima"],
  ].filter(([n]) => n).map(([n, where]) => `${n} ${where}`);
  return (
    <p>
      Entre las primaveras anteriores a las obras y las posteriores, el índice de verdor de la vegetación (NDVI) de la planta{" "}
      {delta < 0 ? "bajó" : "subió"} {ndvi(Math.abs(delta))} puntos respecto a los campos de {landName(history.agriculture.code)} cercanos.{" "}
      {unclear && <strong>No se aprecia un cambio claro. </strong>}
      Antes de las obras, la diferencia de la planta con esos campos ya variaba entre {signedNdvi(gaps.before_range[0])} y{" "}
      {signedNdvi(gaps.before_range[1])} según el año. De las {total} primaveras con paneles, quedan respecto a ese
      margen {list.format(placed)}.
    </p>
  );
}

/** The figures behind the summary: medians of all complete springs. */
export function SpringMedians({ data }: { data: Satellite }) {
  const { before, after, change, agriculture } = data.history;
  const rows = [["site", "Planta"], ["matched", `Campos de ${landName(agriculture.code)}`]] as const;
  return (
    <table className={shared.comparison}>
      <caption>NDVI de primavera, mediana de varios años</caption>
      <thead><tr>
        <th scope="col">Zona</th>
        <th scope="col">Antes ({before.years.length} años)</th>
        <th scope="col">Después ({after.years.length} años)</th>
        <th scope="col">Cambio</th>
      </tr></thead>
      <tbody>{rows.map(([k, label]) => (
        <tr key={k}>
          <th scope="row">{label}</th>
          <td>{ndvi(before.median[k])}</td><td>{ndvi(after.median[k])}</td><td>{signedNdvi(change[k])}</td>
        </tr>
      ))}</tbody>
      <tfoot><tr><th scope="row" colSpan={3}>Cambio en la planta menos cambio en los campos</th><td>{signedNdvi(change.adjusted_matched)}</td></tr></tfoot>
    </table>
  );
}

export function SpringHistory({ data }: { data: Satellite }) {
  const { history, spring } = data;
  const { before, after, change, agriculture, annual, leave_one_out: omitted } = history;
  const reversals = reversalsOf(history);
  const [a, b] = spring.years.map((year) => annual.find((r) => r.year === year)!);
  const deltas = omitted.map((row) => row.adjusted_matched);
  const land = landName(agriculture.code);
  return (
    <section className={styles.history} aria-labelledby="primaveras">
      <h3 id="primaveras">¿Se mantiene la diferencia al comparar más años?</h3>
      <p>
        Antes de las obras, casi toda la superficie de la planta figuraba como terreno de {land} en CORINE 2018.
        En el entorno, el {formatNumber(agriculture.ring_pct, 1)} % tenía ese uso. Comparamos la planta con todo
        el entorno y también solo con esos campos.
      </p>
      <table className={styles.results}>
        <caption>Cambio en la planta menos cambio en la zona de comparación</caption>
        <thead>
          <tr><th scope="col">Zona de comparación</th><th scope="col">{spring.years.join(" y ")}</th><th scope="col">Varias primaveras</th></tr>
        </thead>
        <tbody>
          <tr><th scope="row">Todo el entorno</th><td>{signedNdvi(spring.change.adjusted)}</td><td>{signedNdvi(change.adjusted)}</td></tr>
          <tr><th scope="row">Solo {land}</th><td>{signedNdvi(history.matched_pair.change.adjusted)}</td><td>{signedNdvi(change.adjusted_matched)}</td></tr>
        </tbody>
      </table>
      <p className="pie">
        La última columna compara las medianas de {before.years.length} primaveras anteriores y {after.years.length} posteriores.
        Se excluyen la transición y los años sin tomas válidas en los tres meses.
      </p>
      <p>
        <strong>{reversals.length ? `El signo cambia al excluir ${reversals.map((r) => r.year).join(" o ")}.` : "El signo se mantiene al excluir cualquier año."}</strong>{" "}
        Al quitar una primavera cada vez, la diferencia frente a los campos de {land} va de {signedNdvi(Math.min(...deltas))} a {signedNdvi(Math.max(...deltas))} puntos.
      </p>
      <h4>La lluvia y la temperatura de la zona</h4>
      <p>
        De marzo a mayo de {a!.year} se estimaron {formatNumber(a!.rain_mm, 1)} mm de lluvia y una temperatura media de {formatNumber(a!.temperature_c, 1)} °C.
        En {b!.year} fueron {formatNumber(b!.rain_mm, 1)} mm y {formatNumber(b!.temperature_c, 1)} °C.
        Estas cifras ayudan a interpretar cada primavera. No se ha descontado el efecto del tiempo.
      </p>
      <details>
        <summary>Ver las primaveras de {annual[0]!.year} a {annual.at(-1)!.year} y los años sin datos</summary>
        <p className="pie">
          «Campo» incluye solo el {land} del entorno. La lluvia previa abarca de octubre a febrero, cuando el suelo puede acumular agua.
          Las dos columnas de lluvia usan la misma escala. La temperatura y el NDVI corresponden a marzo, abril y mayo.
        </p>
        <SeasonalTable annual={annual} />
        <p className="pie">
          Antes de las obras, la mediana de la diferencia absoluta de NDVI con la planta era de {ndvi(before.median_absolute_gap.control)} puntos
          en todo el entorno y de {ndvi(before.median_absolute_gap.matched)} al elegir solo {land}.
          Coincidir en el uso del suelo no garantiza que coincidan el cultivo, el riego o las fechas de cosecha.
        </p>
        <p className="pie">
          Se usan los mismos píxeles en todas las primaveras completas. Por eso las cifras pueden variar ligeramente respecto a la comparación de dos años.
          Las estimaciones de ERA5 representan una zona de unos 25 km y son comunes a la planta y al entorno.
        </p>
      </details>
      <p className="pie">
        <a href="https://land.copernicus.eu/en/products/corine-land-cover/clc2018">CORINE 2018</a> (Copernicus, Agencia Europea de Medio Ambiente)
        {" · "}ERA5 (C3S, ECMWF) vía <a href="https://open-meteo.com/en/docs/historical-weather-api">Open-Meteo</a> (CC BY 4.0).
      </p>
    </section>
  );
}
