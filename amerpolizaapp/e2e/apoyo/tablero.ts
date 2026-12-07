/** Utilidades de las pruebas E2E del tablero (HU-038). Datos sintéticos. */

import { expect, type Page } from '@playwright/test';
import { llamarApi } from './catalogos';
import { sufijo } from './clientes';
import { crearPolizaEnBase, numeroUnico, type PolizaNueva } from './polizas';
import { enLaBaseDePruebas, ingresar, PASSWORD } from './sesion';

/** `GET /api/dashboard/resumen` (HU-038), con lo que leen las pruebas. */
export type ResumenApi = {
  alcance: 'agencia' | 'propia';
  indicadores: {
    polizas_vigentes: { valor: number; anterior: number; variacion: number | null };
    primas_mes: { valor: string; anterior: string; variacion: number | null; polizas: number };
    comisiones_mes: { valor: string } | null;
    cartera: { saldo: string; vencido: string; cuotas_vencidas: number } | null;
    renovaciones: { polizas: number; prima: string; vencidas_sin_renovar: number };
  };
  produccion: { serie: { mes: string; prima: string; polizas: number; actual: boolean }[] };
  cartera: { saldo: string; tramos: { clave: string; saldo: string; cuotas: number }[] } | null;
  composicion: { aseguradoras: { nombre: string; porcentaje: number }[]; vendedores: unknown[] | null };
  para_hoy: {
    vencidas: number;
    por_vencer: number;
    cuotas_vencidas: { cuotas: number; saldo: string } | null;
    compromisos: { total: number; elementos: { numero: string }[] } | null;
  };
};

/** `GET /api/dashboard/resumen` con la sesión de la página. */
export async function resumenPorApi(page: Page): Promise<ResumenApi> {
  const { estado, cuerpo } = await llamarApi<ResumenApi>(page, 'GET', '/dashboard/resumen');
  expect(estado).toBe(200);
  return cuerpo;
}

/**
 * Crea un asesor comercial nuevo (sede Duitama) en la base E2E y devuelve su correo.
 *
 * Su cartera empieza vacía: así los indicadores del tablero se pueden comprobar con valores
 * exactos aunque otras pruebas de la corrida hayan registrado pólizas.
 */
export function crearAsesorEnBase(): string {
  const correo = `asesor.${sufijo()}@amerseguros.com`.toLowerCase();
  enLaBaseDePruebas(
    [
      'from apps.sedes.models import Sede',
      'from apps.usuarios.models import Usuario',
      `Usuario.objects.create_user(correo="${correo}", password="${PASSWORD}",`,
      '    nombre="Asesor Tablero E2E", rol=Usuario.Rol.ASESOR,',
      '    sede=Sede.objects.get(nombre="Duitama"), estado=Usuario.Estado.ACTIVO)',
      'print("ok")',
    ].join('\n'),
  );
  return correo;
}

/**
 * Una cuenta Técnico activa (HU-049, el antiguo perfil Recepción) en la base E2E: ve la cartera
 * y el cobro (`cobros.ver`) pero no las comisiones (`comisiones.ver`).
 */
export function crearTecnicoEnBase(): string {
  const correo = `tecnico.${sufijo()}@amerseguros.com`.toLowerCase();
  enLaBaseDePruebas(
    [
      'from apps.sedes.models import Sede',
      'from apps.usuarios.models import Usuario',
      `Usuario.objects.create_user(correo="${correo}", password="${PASSWORD}",`,
      '    nombre="Técnico E2E", rol=Usuario.Rol.TECNICO,',
      '    sede=Sede.objects.get(nombre="Duitama"), estado=Usuario.Estado.ACTIVO)',
      'print("ok")',
    ].join('\n'),
  );
  return correo;
}

/** Id de un cliente de la semilla que ya es Cliente (registrarle pólizas no lo cambia). */
let clienteEnCache: number | null = null;

export function clienteDeLaSemilla(): number {
  clienteEnCache ??= Number(
    enLaBaseDePruebas(
      'from apps.clientes.models import Cliente;' +
        'print(Cliente.objects.filter(estado="Cliente").order_by("pk").first().pk)',
    ),
  );
  return clienteEnCache;
}

/** Registra una póliza del asesor (prima anual de $ 1.190.000, la de `crearPolizaEnBase`). */
export function polizaDe(correoAsesor: string, datos: Partial<PolizaNueva> = {}): number {
  return crearPolizaEnBase({
    numero: numeroUnico('TAB'),
    clienteId: clienteDeLaSemilla(),
    sede: 'Duitama',
    correoAsesor,
    ...datos,
  });
}

/** Ingresa con una cuenta cualquiera y espera el tablero. */
export async function entrarCon(page: Page, correo: string): Promise<void> {
  await page.goto('/login');
  await ingresar(page, correo);
  await expect(page).toHaveURL(/\/dashboard$/);
}

/** "$ 1.190.000" a partir de un número de pesos (el `fmt()` de la SPA). */
export const fmt = (n: number) => '$ ' + new Intl.NumberFormat('es-CO').format(Math.round(n));

export type PolizaDeCartera = {
  /** Prefijo del número (se completa con un sufijo único). */
  prefijo: string;
  /** Días respecto a hoy. */
  inicio?: number;
  fin: number;
  /** Días respecto a hoy; por omisión, 8 días antes del inicio. */
  expedicion?: number;
  estado?: 'Vigente' | 'Cancelada' | 'Renovada';
  renovable?: boolean;
  /** Posición de la aseguradora en el catálogo (por id); por omisión Allianz de la semilla. */
  aseguradora?: number;
};

/**
 * Registra varias pólizas del asesor en una sola llamada al shell de Django (por
 * `registrar_alta`, con su plan de cuotas Único: una cuota que vence 30 días después del inicio).
 * Prima anual y total a pagar de $ 1.190.000. Devuelve número e id de cada una, en orden.
 */
export function carteraDe(correoAsesor: string, polizas: PolizaDeCartera[]): { numero: string; id: number }[] {
  const filas = polizas.map((p) => ({
    numero: numeroUnico(p.prefijo),
    inicio: p.inicio ?? Math.min(p.fin, 0) - 300,
    fin: p.fin,
    expedicion: p.expedicion ?? null,
    estado: p.estado ?? 'Vigente',
    renovable: p.renovable ?? true,
    aseguradora: p.aseguradora ?? null,
  }));
  const salida = enLaBaseDePruebas(
    [
      'import json',
      'from datetime import timedelta',
      'from decimal import Decimal',
      'from django.utils import timezone',
      'from apps.catalogos.models import Aseguradora, Ramo',
      'from apps.clientes.models import Cliente',
      'from apps.polizas.models import Poliza',
      'from apps.polizas.services import registrar_alta',
      'from apps.sedes.models import Sede',
      'from apps.usuarios.models import Usuario',
      'hoy = timezone.localdate()',
      `asesor = Usuario.objects.get(correo="${correoAsesor}")`,
      'sede = Sede.objects.get(nombre="Duitama")',
      'ramo = Ramo.objects.get(subramo="Vehículos livianos")',
      `cliente = Cliente.objects.get(pk=${clienteDeLaSemilla()})`,
      'aseguradoras = list(Aseguradora.objects.order_by("pk"))',
      'allianz = Aseguradora.objects.get(nit="860.026.182-5")',
      'ids = []',
      `for f in json.loads('${JSON.stringify(filas)}'):`,
      '    p = Poliza(numero=f["numero"], ramo=ramo, cliente=cliente, sede=sede, asesor=asesor,',
      '        aseguradora=allianz if f["aseguradora"] is None else aseguradoras[f["aseguradora"]],',
      '        fecha_inicio=hoy + timedelta(days=f["inicio"]), fecha_fin=hoy + timedelta(days=f["fin"]),',
      '        fecha_expedicion=None if f["expedicion"] is None else hoy + timedelta(days=f["expedicion"]),',
      '        riesgo="Riesgo E2E", prima_neta=Decimal("1000000"), valor_iva=Decimal("190000"),',
      '        prima_total=Decimal("1190000"), total_pagar=Decimal("1190000"), pct_iva=Decimal("19"),',
      '        pct_comision=Decimal("15"), valor_comision=Decimal("150000"))',
      '    registrar_alta(asesor, p)',
      '    Poliza.objects.filter(pk=p.pk).update(estado=f["estado"], renovable=f["renovable"])',
      '    ids.append(p.pk)',
      'print(json.dumps(ids))',
    ].join('\n'),
  );
  const ids = JSON.parse(salida) as number[];
  return filas.map((f, i) => ({ numero: f.numero, id: ids[i] }));
}

/** Días desde hoy hasta el día 1 del mes anterior (hora local, la misma del API en pruebas). */
export function diasAlInicioDelMesAnterior(): number {
  const hoy = new Date();
  const base = Date.UTC(hoy.getFullYear(), hoy.getMonth(), hoy.getDate());
  return Math.round((Date.UTC(hoy.getFullYear(), hoy.getMonth() - 1, 1) - base) / 86_400_000);
}
