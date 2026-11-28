import type { Client, Policy, PolizaEstado } from '../types';

/** HU-015 CA-6: pesos colombianos, separador de miles y sin decimales (`$ 14.880.000`). */
export function fmt(n: number): string {
  return '$ ' + new Intl.NumberFormat('es-CO').format(Math.round(n));
}

/** Un valor monetario del API (texto decimal, "14880000.00") con el formato de `fmt`. */
export function pesos(valor: string | number | null | undefined): string {
  const n = Number(valor ?? 0);
  return fmt(Number.isFinite(n) ? n : 0);
}

/**
 * HU-021 CA-5: un valor en pesos abreviado en millones, con un decimal como máximo y el
 * separador de miles de Colombia: `4812000000` → `$4.812M`, `171930000` → `$171,9M`.
 */
export function millones(valor: string | number | null | undefined): string {
  const n = Number(valor ?? 0);
  const enMillones = Number.isFinite(n) ? n / 1_000_000 : 0;
  return '$' + new Intl.NumberFormat('es-CO', { maximumFractionDigits: 1 }).format(enMillones) + 'M';
}

/**
 * HU-021 CA-2: variación porcentual con un decimal como máximo y su flecha (`▲ 4,2%`,
 * `▼ 12,5%`, `= 0%`). `null` cuando no hay variación (CA-3).
 */
export function variacionTexto(variacion: number | null | undefined): string | null {
  if (variacion === null || variacion === undefined || !Number.isFinite(variacion)) return null;
  const texto = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 1 }).format(Math.abs(variacion));
  const flecha = variacion > 0 ? '▲' : variacion < 0 ? '▼' : '=';
  return `${flecha} ${texto}%`;
}

/** Clase de color de una variación: verde al alza, rojo a la baja, neutra sin cambio. */
export function variacionClase(variacion: number): string {
  return variacion > 0 ? 'up' : variacion < 0 ? 'dn' : '';
}

/** HU-023 CA-4: altura de una barra frente al mayor valor de la serie; 0 % si todo es cero. */
export function alturaBarra(valor: number, mayor: number): string {
  if (!(mayor > 0) || !(valor > 0)) return '0%';
  return Math.round((valor / mayor) * 100) + '%';
}

export function initialsOf(name: string): string {
  const p = name.replace(/[—-].*/, '').trim().split(/\s+/);
  return (((p[0] || '')[0] || '') + ((p[1] || '')[0] || '')).toUpperCase();
}

export interface ClientPolicy {
  num: string;
  ramo: string;
  aseg: string;
  prima: number;
  estado: PolizaEstado;
}

/** Genera pólizas sintéticas para el detalle de un cliente, en función de su conteo `polizas` */
export function genPolizasFor(c: Client): ClientPolicy[] {
  if (!c.polizas) return [];
  const ramosList = ['Autos', 'Cumplimiento', 'RC', 'Vida', 'Salud'];
  const asegs = ['Seguros SURA', 'Mundial de Seguros', 'Seguros Bolívar', 'Allianz', 'Solidaria'];
  const bases = [2980000, 8320000, 5640000, 18600000, 9420000];
  const prefs = ['AUT', 'CUM', 'RC', 'VID', 'SAL'];
  const out: ClientPolicy[] = [];
  for (let i = 0; i < c.polizas; i++) {
    const k = i % 5;
    out.push({
      num: prefs[k] + '-' + (1000 + (i * 137) % 9000) + '-' + c.id.slice(1),
      ramo: ramosList[k],
      aseg: asegs[i % 5],
      prima: bases[k] + i * 250000,
      estado: i === 0 && c.polizas > 1 ? 'Por vencer' : 'Vigente',
    });
  }
  return out;
}

export function agFlag(v: boolean): string {
  return v ? 'ag-yes' : 'ag-no';
}

export function clientTipoClasses(tipo: Client['tipo']) {
  return {
    cavCls: tipo === 'Empresa' ? 'emp' : tipo === 'Consorcio' ? 'con' : '',
    tpCls: tipo === 'Empresa' ? 'tp-emp' : tipo === 'Consorcio' ? 'tp-con' : 'tp-per',
    tpLabel: tipo.toUpperCase(),
  };
}

export function clientEstadoCls(estado: Client['estado']): string {
  return estado === 'Cliente' ? 'st-vigente' : estado === 'Prospecto' ? 'st-vencer' : 'st-off';
}

export function productionChart(raw: { m: string; v: number }[]) {
  const maxP = Math.max(...raw.map((x) => x.v));
  return raw.map((x, i) => ({
    m: x.m,
    pct: Math.round((x.v / maxP) * 100) + '%',
    cls: i === raw.length - 1 ? 'on' : '',
  }));
}

export interface RamoCartera {
  name: string;
  label: string;
  count: string;
  pct: string;
}

export function ramosCartera(policies: Policy[]): RamoCartera[] {
  const agg: Record<string, number> = {};
  const count: Record<string, number> = {};
  policies.forEach((p) => {
    agg[p.ramo] = (agg[p.ramo] || 0) + p.prima;
    count[p.ramo] = (count[p.ramo] || 0) + 1;
  });
  const maxR = Math.max(...Object.values(agg));
  return Object.entries(agg)
    .sort((a, b) => b[1] - a[1])
    .map(([name, v]) => ({
      name,
      label: fmt(v),
      count: count[name] + ' pólizas',
      pct: Math.round((v / maxR) * 100) + '%',
    }));
}
