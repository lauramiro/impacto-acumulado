import Image from "next/image";
import Link from "next/link";
import type { Satellite } from "@/lib/data/satellite";
import { formatHa, formatMonth } from "@/lib/format";
import { SpringHistory, SpringMedians, SpringSummary } from "./spring-history";
import styles from "./satellite.module.css";

import { ndvi as value, signedNdvi as signed } from "./ndvi";
const monthName = new Intl.DateTimeFormat("es-ES", { month: "long", timeZone: "UTC" });

const context: Record<string, string> = {
  "BOE-A-2019-11702": "La resolución de Las Quinientas prevé mantener vegetación entre los paneles y da preferencia al pastoreo ovino.",
  "BOE-A-2022-8050": "En Dulcinea, el promotor preveía dejar de usar los pozos y las balsas de riego.",
  "BOE-A-2022-8441": "El proyecto de Aljarafe contempla sembrar hierbas autóctonas bajo los paneles y mantenerlas con ovejas o siega.",
};

function Sensitivity({ data }: { data: Satellite }) {
  const { spring, pooled, monthly } = data;
  const estimates = [
    { label: "Por mes", delta: spring.change.adjusted },
    { label: "Por toma", delta: pooled.change.adjusted },
    { label: "Sin el borde", delta: spring.change.inner_adjusted },
  ];
  // Keep the same symmetric scale across the pilot, with room for larger estimates.
  const limit = Math.max(0.5, ...estimates.map(({ delta }) => Math.ceil(Math.abs(delta) * 10) / 10));
  const tick = limit.toLocaleString("es-ES");
  const reversed = spring.change.adjusted * pooled.change.adjusted < 0;
  return (
    <figure className={styles.sensitivity} aria-labelledby="sensibilidad-ndvi">
      <figcaption id="sensibilidad-ndvi">¿Cuánto cambia la comparación de dos años según el cálculo?</figcaption>
      <p>Los puntos muestran el cambio en la planta menos el del entorno. En cero, las dos zonas cambiaron por igual.</p>
      <div className={styles.axis} aria-hidden="true">
        <span>−{tick}</span><span>0</span><span>+{tick}</span>
      </div>
      <dl className={styles.plot}>
        {estimates.map(({ label, delta }) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>
              <span className={styles.track} aria-hidden="true">
                <span style={{ left: `${50 + 50 * delta / limit}%` }} />
              </span>
              <span className="dato">{signed(delta)}</span>
            </dd>
          </div>
        ))}
      </dl>
      <p className="pie">
        El cálculo principal da el mismo peso a cada mes. El segundo agrupa todas las tomas. El tercero repite
        el cálculo mensual sin los 10 m exteriores de cada bloque.
      </p>
      {reversed && (
        <p><strong>La diferencia cambia de signo.</strong> Al agrupar las tomas, el cambio es de
          {" "}{signed(pooled.change.site)} en la planta y de {signed(pooled.change.control)} en el entorno.
          {spring.change.site > 0 && pooled.change.site > 0 && " En la planta el NDVI sube con ambos métodos."}</p>
      )}
      <table className={styles.samples}>
        <caption>NDVI mensual en la planta y número de tomas</caption>
        <thead><tr><th scope="col">Mes</th>{spring.years.map((year) => <th key={year} scope="col">{year}</th>)}</tr></thead>
        <tbody>
          {spring.months.map((month) => (
            <tr key={month}>
              <th scope="row">{monthName.format(Date.UTC(spring.years[0], month - 1))}</th>
              {spring.years.map((year) => {
                const row = monthly.find((r) => r.month === `${year}-${String(month).padStart(2, "0")}`);
                return (
                  <td key={year}>
                    {row?.ndvi ? <>
                      {value(row.ndvi.site)}
                      <span className={styles.count} aria-hidden="true">{row.scenes.map(({ date }) => <i key={date} />)}</span>
                      <span className="visually-hidden">, {row.scenes.length} {row.scenes.length === 1 ? "toma" : "tomas"}</span>
                    </> : "Sin dato"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="pie">Cada raya representa una toma utilizada. Al agrupar las tomas, los meses con más imágenes pesan más.</p>
    </figure>
  );
}

export function SatelliteComparison({ data }: { data: Satellite }) {
  const { project_id: id, spring, pretrend, image } = data;
  const [before, after] = spring.years;
  const { adjusted } = spring.change;
  const works = data.visual_checks[1].split("_")[2]!.slice(0, 4);
  const outline = image.outline.map((ring) => `M${ring.map((point) => point.join(",")).join(" ")}Z`).join("");
  return (
    <section aria-labelledby="satelite" className={styles.section}>
      <h2 id="satelite">Antes y después desde satélite</h2>
      <SpringSummary data={data} />
      <label className={styles.toggle}>
        <input type="checkbox" /> Mostrar el contorno medido en ambas imágenes
      </label>
      <div className={styles.pair}>
        {(["before", "after"] as const).map((phase, i) => {
          const year = spring.years[i]!;
          const count = data.monthly.filter((m) => m.month.startsWith(String(year)) && spring.months.includes(Number(m.month.slice(5))))
            .reduce((n, m) => n + m.scenes.length, 0);
          return (
            <figure key={phase}>
              <figcaption>
                <strong>{i === 0 ? "Antes" : "Después"} · {year}</strong>
                <span className="pie">Marzo a mayo · {count} tomas</span>
              </figcaption>
              <div className={styles.frame}>
                <Image unoptimized src={`/data/satellite/${id}-${phase}.webp`} width={image.width} height={image.height}
                  alt={i === 0 ? `Parcelas agrícolas antes de las obras de ${data.name}` : `Bloques de paneles solares de ${data.name} sobre las antiguas parcelas`} />
                <svg viewBox={`0 0 ${image.width} ${image.height}`} aria-hidden="true" fill="none">
                  <path d={outline} stroke="#1a1d1b" strokeWidth="2.5" vectorEffect="non-scaling-stroke" />
                  <path d={outline} stroke="white" strokeWidth="1.25" vectorEffect="non-scaling-stroke" />
                </svg>
              </div>
              <div className={`pie ${styles.scale}`}>
                <span style={{ width: `${50000 / (image.width * image.pixel_m)}%` }} />500 m
              </div>
            </figure>
          );
        })}
      </div>
      <p className="pie">
        Mismo encuadre y escala de color. Las obras ya se distinguen en {works}. Se midieron {formatHa(data.area_ha)} de
        bloques visibles. El BOE declara {formatHa(data.hectares)} para el proyecto.
        {" "}Contiene datos modificados de Copernicus Sentinel {before} y {after}.
      </p>
      <SpringMedians data={data} />
      <p>
        No se puede atribuir el cambio a la instalación. El cultivo y la lluvia de cada año también influyen, y un píxel puede
        mezclar paneles, sombra, suelo y vegetación. El NDVI no mide biodiversidad, calidad del suelo ni legalidad.
      </p>
      <details>
        <summary>Ver detalles del cálculo y datos por año</summary>
        <table className={styles.comparison}>
          <caption>Mediana de NDVI de marzo a mayo en los dos años de las imágenes</caption>
          <thead><tr><th scope="col">NDVI</th><th scope="col">{before}</th><th scope="col">{after}</th><th scope="col">Cambio</th></tr></thead>
          <tbody>
            {(["site", "control"] as const).map((k) => (
              <tr key={k}>
                <th scope="row">{k === "site" ? "Planta" : "Entorno"}</th>
                <td>{value(spring.before[k])}</td><td>{value(spring.after[k])}</td><td>{signed(spring.change[k])}</td>
              </tr>
            ))}
          </tbody>
          <tfoot><tr><th scope="row" colSpan={3}>Cambio en la planta menos cambio en el entorno</th><td>{signed(adjusted)}</td></tr></tfoot>
        </table>
        <p className="pie">Son solo dos primaveras y el cultivo de cada año influye mucho. El entorno es una franja entre 500 m y 2 km de la planta. El cálculo principal da el mismo peso a marzo, abril y mayo.</p>
        <SpringHistory data={data} />
        <Sensitivity data={data} />
        <h3>Otras diferencias entre las dos zonas</h3>
        <p>
          En una comparación de dos primaveras anteriores a las obras ya había una diferencia
          de {signed(pretrend.change.adjusted)} puntos entre los cambios de ambas zonas ({pretrend.months.length === 2 ? "marzo y mayo" : "marzo a mayo"} de {pretrend.years.join(" y ")}).
        </p>
        {context[data.boe] && (
          <p>{context[data.boe]} El <a href={`https://www.boe.es/diario_boe/txt.php?id=${data.boe}`}>BOE recoge lo previsto</a>.
            No hemos comprobado si se llevó a cabo ni cuánto pudo influir en el verdor.</p>
        )}
        <details>
          <summary>Ver la serie mensual de NDVI</summary>
          <p className="pie">Sin dato cuando ninguna toma supera los filtros de calidad. Las cifras se redondean después del cálculo.</p>
          <table>
            <caption className="visually-hidden">NDVI mensual y número de tomas válidas</caption>
            <thead><tr><th scope="col">Mes</th><th scope="col">Planta</th><th scope="col">Entorno</th><th scope="col">Tomas</th></tr></thead>
            <tbody>{data.monthly.map(({ month, scenes, ndvi }) => (
              <tr key={month}><th scope="row">{formatMonth(month)}</th>
                {ndvi ? <><td>{value(ndvi.site)}</td><td>{value(ndvi.control)}</td></> : <td colSpan={2}>Sin dato</td>}
                <td>{scenes.length}</td>
              </tr>
            ))}</tbody>
          </table>
        </details>
      </details>
      <p><Link href="/metodologia#satelite">Método y límites</Link> · <a href={`/data/satellite/${id}.json`} download>Descargar valores y escenas (JSON)</a></p>
    </section>
  );
}
