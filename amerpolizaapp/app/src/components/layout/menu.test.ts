/** HU-002 — cálculo de los ítems del menú visibles según los permisos del rol. */

import { describe, expect, it } from 'vitest';
import type { Seccion } from '../../api/sesion';
import { gruposVisibles, MENU, tienePermiso } from './menu';

const TODAS: Seccion[] = ['dashboard', 'clientes', 'polizas', 'cobros', 'configuracion'];
const SIN_CONFIGURACION: Seccion[] = ['dashboard', 'clientes', 'polizas', 'cobros'];

function resumen(permisos: readonly string[] | undefined) {
  return gruposVisibles(permisos).map((g) => [g.titulo, g.items.map((i) => i.etiqueta)]);
}

describe('gruposVisibles', () => {
  it('HU-002 CA-5 · el Administrador ve los cinco ítems en sus tres grupos (HU-033: Cobros)', () => {
    expect(resumen(TODAS)).toEqual([
      ['Principal', ['Inicio', 'Clientes']],
      ['Operación', ['Pólizas', 'Cobros']],
      ['Sistema', ['Configuración']],
    ]);
  });

  it('HU-002 CA-5 · sin permiso de configuración desaparecen el ítem y el grupo Sistema', () => {
    expect(resumen(SIN_CONFIGURACION)).toEqual([
      ['Principal', ['Inicio', 'Clientes']],
      ['Operación', ['Pólizas', 'Cobros']],
    ]);
  });

  it('HU-033 · sin `cobros.ver` (Recepción) no aparece Cobros', () => {
    expect(resumen(['dashboard', 'clientes', 'polizas'])).toEqual([
      ['Principal', ['Inicio', 'Clientes']],
      ['Operación', ['Pólizas']],
    ]);
  });

  it('conserva el orden del menú aunque los permisos lleguen desordenados', () => {
    expect(resumen(['configuracion', 'cobros', 'polizas', 'clientes', 'dashboard'])).toEqual(resumen(TODAS));
  });

  it('un grupo con parte de sus ítems sólo muestra los permitidos', () => {
    expect(resumen(['clientes'])).toEqual([['Principal', ['Clientes']]]);
  });

  it('sin permisos el menú queda vacío', () => {
    expect(gruposVisibles([])).toEqual([]);
  });

  it('sin la lista de permisos (dato ausente) el menú queda vacío', () => {
    expect(gruposVisibles(undefined)).toEqual([]);
  });

  it('ignora secciones que el menú no conoce', () => {
    expect(resumen(['dashboard', 'reportes'])).toEqual([['Principal', ['Inicio']]]);
  });

  it('no modifica la definición del menú', () => {
    const antes = JSON.stringify(MENU);
    gruposVisibles(['dashboard']);
    expect(JSON.stringify(MENU)).toBe(antes);
  });

  it('cada ítem tiene su ruta y un data-testid estable', () => {
    const items = gruposVisibles(TODAS).flatMap((g) => g.items);
    expect(items.map((i) => [i.ruta, i.testid])).toEqual([
      ['/dashboard', 'menu-dashboard'],
      ['/clientes', 'menu-clientes'],
      ['/polizas', 'menu-polizas'],
      ['/cobros', 'menu-cobros'],
      ['/configuracion', 'menu-configuracion'],
    ]);
  });
});

describe('tienePermiso', () => {
  it('es verdadero si la sección está en los permisos', () => {
    expect(tienePermiso(TODAS, 'configuracion')).toBe(true);
  });

  it('es falso si la sección no está', () => {
    expect(tienePermiso(SIN_CONFIGURACION, 'configuracion')).toBe(false);
  });

  it('es falso sin la lista de permisos', () => {
    expect(tienePermiso(undefined, 'dashboard')).toBe(false);
  });
});
