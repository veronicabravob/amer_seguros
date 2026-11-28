/** HU-005 — módulo del API de ramos. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  actualizarRamo,
  cambiarEstadoRamo,
  crearRamo,
  eliminarRamo,
  fechaCorta,
  listarRamos,
  listarRamosPrincipales,
  obtenerRamo,
} from './ramos';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(200, [])));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const llamada = (n = 0) => vi.mocked(fetch).mock.calls[n];

describe('rutas', () => {
  it('lista con q y activo, sin q vacío', async () => {
    await listarRamos({ q: ' hdi ', activo: false });
    await listarRamos({ q: '' });

    expect(llamada(0)[0]).toBe('/api/ramos?q=hdi&activo=false');
    expect(llamada(1)[0]).toBe('/api/ramos');
  });

  it('detalle, alta, edición, estado y eliminación', async () => {
    const datos = {
      ramo_principal_id: 1,
      subramo: 'Livianos',
      calcular_iva_gastos: true,
      aplica_iva: true,
      mostrar_mapa_oportunidad: false,
      comisiones: [{ aseguradora_id: 1, pct: '15.00', gastos_defecto: '0' }],
    };
    await obtenerRamo(3);
    await crearRamo(datos);
    await actualizarRamo(3, datos);
    await cambiarEstadoRamo(3, false);
    vi.mocked(fetch).mockResolvedValueOnce(respuesta(204, null));
    await eliminarRamo(3);

    expect(llamada(0)[0]).toBe('/api/ramos/3');
    expect(llamada(1)).toEqual(['/api/ramos', expect.objectContaining({ method: 'POST' })]);
    expect(JSON.parse(llamada(1)[1]!.body as string)).toEqual(datos);
    expect(llamada(2)).toEqual(['/api/ramos/3', expect.objectContaining({ method: 'PUT' })]);
    expect(llamada(3)).toEqual([
      '/api/ramos/3/estado',
      expect.objectContaining({ method: 'PATCH', body: '{"activo":false}' }),
    ]);
    expect(llamada(4)).toEqual(['/api/ramos/3', expect.objectContaining({ method: 'DELETE' })]);
  });
});

describe('ramos principales (HU-005 D13)', () => {
  it('el formulario pide sólo los activos al catálogo configurable', async () => {
    await listarRamosPrincipales({ activo: true });
    await listarRamosPrincipales();

    expect(llamada(0)[0]).toBe('/api/parametros/ramos-principales?activo=true');
    expect(llamada(1)[0]).toBe('/api/parametros/ramos-principales');
  });
});

describe('fechaCorta', () => {
  it('formatea como el prototipo', () => {
    expect(fechaCorta('2026-01-02T10:00:00')).toBe('02 Ene 2026');
    expect(fechaCorta('2026-11-10T23:00:00')).toBe('10 Nov 2026');
  });

  it('una fecha inválida queda vacía', () => {
    expect(fechaCorta('no es fecha')).toBe('');
  });
});
