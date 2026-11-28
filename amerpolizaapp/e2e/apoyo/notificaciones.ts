/** Utilidades de las pruebas E2E de notificaciones (HU-026). */

import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, type Page } from '@playwright/test';
import { llamarApi } from './catalogos';
import { cedulaNueva, sufijo } from './clientes';
import { enLaBaseDePruebas } from './sesion';

const API = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'api');

export type ClienteNotificable = { id: number; correo: string };

/**
 * Crea por el API un cliente con correo (dominio reservado `.test`, nunca un buzón real), que
 * autorizó el tratamiento de datos y con los avisos de póliza y cobros activos.
 */
export async function clienteNotificable(
  page: Page,
  extra: Record<string, unknown> = {},
): Promise<ClienteNotificable> {
  const marca = sufijo();
  const correo = `aviso.${marca}@ejemplo.test`.toLowerCase();
  const { estado, cuerpo } = await llamarApi<{ id: number }>(page, 'POST', '/clientes', {
    tipo: 'Persona',
    documento: cedulaNueva(),
    nombres: 'Aviso',
    apellidos: `E2E ${marca}`,
    telefono: '+57 311 000 0026',
    correo,
    autoriza_datos: true,
    notif_poliza_por_vencer: true,
    notif_cobros_por_vencer: true,
    ...extra,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return { id: cuerpo.id, correo };
}

/** Corre el proceso diario sólo para un cliente y devuelve lo que imprime. */
export function correrAvisos(clienteId: number, extra: string[] = []): string {
  return execFileSync(
    'uv',
    ['run', 'python', 'manage.py', 'enviar_avisos', `--cliente=${clienteId}`, ...extra],
    // UTF-8: en Windows la consola de Python usa otra página de códigos y dañaría las tildes.
    { cwd: API, encoding: 'utf-8', env: { ...process.env, AMER_DB: 'e2e', PYTHONIOENCODING: 'utf-8' } },
  );
}

/** Estados de los avisos registrados del cliente, del más antiguo al más reciente. */
export function estadoDeAvisos(clienteId: number): string[] {
  return JSON.parse(
    enLaBaseDePruebas(
      'import json;' +
        'from apps.notificaciones.models import Notificacion;' +
        `print(json.dumps(list(Notificacion.objects.filter(cliente_id=${clienteId}).order_by("id").values_list("estado", flat=True))))`,
    ),
  );
}

/** Pone un correo cualquiera (incluso inválido) sin pasar por la validación del formulario. */
export function fijarCorreoDelCliente(clienteId: number, correo: string) {
  enLaBaseDePruebas(
    'from apps.clientes.models import Cliente;' +
      `Cliente.objects.filter(pk=${clienteId}).update(correo="${correo}")`,
  );
}
