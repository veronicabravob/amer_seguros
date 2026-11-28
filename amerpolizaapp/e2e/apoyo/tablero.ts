/** Utilidades de las pruebas E2E del tablero (HU-021, HU-022, HU-023). */

import { expect, type Page } from '@playwright/test';
import { llamarApi } from './catalogos';
import { sufijo } from './clientes';
import { crearPolizaEnBase, numeroUnico, type PolizaNueva } from './polizas';
import { enLaBaseDePruebas, ingresar, PASSWORD } from './sesion';

export type Indicador = { valor: number; anterior: number; variacion: number | null };

export type KpisApi = {
  fecha_corte: string;
  fecha_comparacion: string;
  alcance: 'agencia' | 'propia';
  polizas_activas: Indicador;
  prima_cartera: { valor: string; anterior: string; variacion: number | null };
  por_vencer: Indicador;
  renovaciones_abiertas: Indicador & { vencidas: number };
};

/** `GET /api/dashboard/kpis` con la sesión de la página. */
export async function kpisPorApi(page: Page): Promise<KpisApi> {
  const { estado, cuerpo } = await llamarApi<KpisApi>(page, 'GET', '/dashboard/kpis');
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
