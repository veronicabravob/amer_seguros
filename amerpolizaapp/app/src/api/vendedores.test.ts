/** HU-017 — reglas del formulario de vendedores y llamadas al API. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import { VENDEDOR } from '../test/vendedor';
import {
  cambiarEstadoVendedor,
  conTipoPersona,
  crearVendedor,
  cuerpoDe,
  editarVendedor,
  formularioDe,
  listarVendedores,
  obtenerVendedor,
  pct,
  validarVendedor,
  VENDEDOR_VACIO,
} from './vendedores';

const valido = { ...VENDEDOR_VACIO, nombre: 'A', documento: '1', sede_id: '2', pct_comision: '10' };

describe('reglas', () => {
  it('RN-1 · porcentajes con dos decimales entre 0 y 100, con coma o punto', () => {
    expect(validarVendedor(valido)).toEqual({});
    expect(validarVendedor({ ...valido, pct_comision: '12,55' })).toEqual({});
    expect(validarVendedor({ ...valido, pct_comision: '100.01' })).toHaveProperty('pct_comision');
    expect(validarVendedor({ ...valido, pct_iva: '1.234' })).toHaveProperty('pct_iva');
    expect(validarVendedor({ ...valido, pct_retencion: '-1' })).toHaveProperty('pct_retencion');
  });

  it('CA-5 · años válidos y sin repetir', () => {
    const conAnios = (anios: { anio: string; pct: string }[]) =>
      validarVendedor({ ...valido, comisiones_por_anio: true, comisiones_anuales: anios });
    expect(conAnios([])).toHaveProperty('comisiones_anuales');
    expect(conAnios([{ anio: '0', pct: '5' }])).toHaveProperty('anio-0');
    expect(conAnios([{ anio: '1', pct: '5' }, { anio: '1', pct: '6' }])).toHaveProperty('anio-1');
    expect(conAnios([{ anio: '1', pct: 'x' }])).toHaveProperty('pct-0');
    expect(conAnios([{ anio: '1', pct: '5' }, { anio: '2', pct: '6' }])).toEqual({});
  });

  it('CA-3 · Jurídica usa NIT; Natural no y no es agencia', () => {
    const juridica = conTipoPersona(VENDEDOR_VACIO, 'Jurídica');
    expect(juridica.tipo_documento).toBe('NIT');
    const natural = conTipoPersona({ ...juridica, es_agencia: true }, 'Natural');
    expect(natural).toMatchObject({ tipo_documento: 'C.C.', es_agencia: false });
    expect(conTipoPersona({ ...VENDEDOR_VACIO, tipo_documento: 'C.E.' }, 'Natural').tipo_documento).toBe('C.E.');
  });

  it('cuerpo y formulario de ida y vuelta', () => {
    const f = formularioDe(VENDEDOR);
    expect(f.comisiones_anuales).toEqual([
      { anio: '1', pct: '12.00' },
      { anio: '2', pct: '8.00' },
    ]);
    const cuerpo = cuerpoDe({ ...f, pct_iva: '', es_agencia: true });
    expect(cuerpo).toMatchObject({ sede_id: 2, pct_iva: '0', es_agencia: false, usuario_id: 4 });
    expect(cuerpo.comisiones_anuales).toEqual([
      { anio: 1, pct: '12.00' },
      { anio: 2, pct: '8.00' },
    ]);
    expect(cuerpoDe({ ...f, comisiones_por_anio: false }).comisiones_anuales).toEqual([]);
    expect(cuerpoDe({ ...f, sede_id: '' }).sede_id).toBeNull();
    expect(pct('12.50')).toBe('12,5%');
  });
});

describe('llamadas', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('rutas y métodos', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) } as Response);
    vi.stubGlobal('fetch', fetchMock);
    await listarVendedores({ q: ' 79 ', activo: false });
    await listarVendedores();
    await obtenerVendedor(7);
    await crearVendedor(valido);
    await editarVendedor(7, valido);
    await cambiarEstadoVendedor(7, false);
    const rutas = fetchMock.mock.calls.map(([url, init]) => `${(init as RequestInit).method} ${url}`);
    expect(rutas).toEqual([
      'GET /api/vendedores?q=79&activo=false',
      'GET /api/vendedores',
      'GET /api/vendedores/7',
      'POST /api/vendedores',
      'PUT /api/vendedores/7',
      'PATCH /api/vendedores/7/estado',
    ]);
  });
});
