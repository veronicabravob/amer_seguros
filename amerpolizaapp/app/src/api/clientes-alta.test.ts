/** HU-009 — validaciones y llamadas del alta de clientes. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  MENSAJE_CORREO,
  MENSAJE_NUMERO,
  MENSAJE_OBLIGATORIO,
  actualizarBorrador,
  clienteVacio,
  crearCliente,
  cuerpoDe,
  descartarBorrador,
  entradaDe,
  hayDatosParaDuplicados,
  listarBorradores,
  numeroDe,
  posiblesDuplicados,
  validarCliente,
  validarDocumento,
  type ClienteApi,
} from './clientes';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(200, {})));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const llamada = (n = 0) => vi.mocked(fetch).mock.calls[n];

const persona = () => ({
  ...clienteVacio('Persona'),
  documento: '1052333444',
  nombres: 'Marina',
  apellidos: 'Ficticia',
  telefono: '+57 311',
});

describe('validarCliente', () => {
  it('persona con los mínimos completos no tiene errores', () => {
    expect(validarCliente('Persona', persona())).toEqual({});
  });

  it('CA-3 · persona sin mínimos señala cada campo', () => {
    expect(validarCliente('Persona', clienteVacio('Persona'))).toEqual({
      documento: MENSAJE_OBLIGATORIO,
      nombres: MENSAJE_OBLIGATORIO,
      apellidos: MENSAJE_OBLIGATORIO,
      telefono: MENSAJE_OBLIGATORIO,
    });
  });

  it('empresa exige NIT, razón social y teléfono, no nombres', () => {
    expect(Object.keys(validarCliente('Empresa', clienteVacio('Empresa'))).sort()).toEqual([
      'documento',
      'razon_social',
      'telefono',
    ]);
  });

  it('CA-4 · correo con formato inválido', () => {
    expect(validarCliente('Persona', { ...persona(), correo: 'sin-arroba' })).toEqual({
      correo: MENSAJE_CORREO,
    });
    expect(validarCliente('Persona', { ...persona(), correo: 'ana@correo.co' })).toEqual({});
  });

  it('RN-4 · ingreso y patrimonio numéricos no negativos', () => {
    const errores = validarCliente('Persona', { ...persona(), ingreso_mensual: '-5', patrimonio: 'mucho' });

    expect(errores).toEqual({ ingreso_mensual: MENSAJE_NUMERO, patrimonio: MENSAJE_NUMERO });
  });

  it('CA-6 · un borrador no exige mínimos pero sí formato', () => {
    expect(validarCliente('Persona', clienteVacio('Persona'), true)).toEqual({});
    expect(validarCliente('Persona', { ...clienteVacio('Persona'), correo: 'x' }, true)).toEqual({
      correo: MENSAJE_CORREO,
    });
  });
});

describe('numeroDe', () => {
  it.each([
    ['', null],
    ['  ', null],
    ['0', '0'],
    ['1500000', '1500000'],
    ['$ 1.500.000,50', '1500000.50'],
    ['1,500,000.25', '1500000.25'],
    ['1.500.000', '1500000'],
    ['12.5', '12.5'],
    ['-1', 'NaN'],
    ['abc', 'NaN'],
  ])('%s → %s', (texto, esperado) => {
    expect(numeroDe(texto)).toBe(esperado);
  });
});

describe('formas de los datos', () => {
  it('empresa y consorcio arrancan con NIT; persona con cédula', () => {
    expect(clienteVacio('Empresa').tipo_documento).toBe('NIT');
    expect(clienteVacio('Consorcio').tipo_documento).toBe('NIT');
    expect(clienteVacio('Persona').tipo_documento).toBe('C.C.');
    expect(clienteVacio('Persona').notif_poliza_por_vencer).toBe(true);
  });

  it('cuerpoDe normaliza números y fecha vacía', () => {
    const cuerpo = cuerpoDe({ ...persona(), ingreso_mensual: '1.000,5', fecha_nacimiento: '' });

    expect(cuerpo).toMatchObject({ ingreso_mensual: '1000.5', patrimonio: null, fecha_nacimiento: null });
  });

  it('entradaDe convierte los nulos del API en campos vacíos', () => {
    const api = {
      ...clienteVacio('Persona'),
      id: 3,
      tipo: 'Persona',
      nombre: 'Ana',
      nombres: 'Ana',
      fecha_nacimiento: null,
      ingreso_mensual: '120.00',
      patrimonio: null,
      autoriza_datos_en: null,
      autoriza_datos_por: null,
      estado: 'Prospecto',
      es_borrador: true,
      creado_en: '',
      actualizado_en: '',
    } as ClienteApi;

    const entrada = entradaDe(api);

    expect(entrada.nombres).toBe('Ana');
    expect(entrada.fecha_nacimiento).toBe('');
    expect(entrada.ingreso_mensual).toBe('120.00');
    expect(entrada.patrimonio).toBe('');
    expect(entrada).not.toHaveProperty('id');
  });
});

describe('llamadas', () => {
  it('crea con POST, el tipo y la marca de borrador', async () => {
    await crearCliente('Persona', persona());
    await crearCliente('Empresa', clienteVacio('Empresa'), true);

    expect(llamada(0)[0]).toBe('/api/clientes');
    expect(llamada(0)[1]).toMatchObject({ method: 'POST' });
    expect(JSON.parse(llamada(0)[1]!.body as string)).toMatchObject({
      tipo: 'Persona',
      borrador: false,
      documento: '1052333444',
    });
    expect(JSON.parse(llamada(1)[1]!.body as string)).toMatchObject({ tipo: 'Empresa', borrador: true });
  });

  it('valida el documento con su tipo', async () => {
    await validarDocumento('C.C.', '79.512', 4);

    expect(llamada()[0]).toBe('/api/clientes/validar-documento?tipo_documento=C.C.&doc=79.512&excluir=4');
  });

  it('HU-040 · busca posibles duplicados con los datos del alta', async () => {
    const valores = { ...clienteVacio('Persona'), nombres: 'Ana', apellidos: 'Prueba', telefono: '3001234567' };
    await posiblesDuplicados(valores, 9);

    const url = llamada()[0] as string;
    expect(url).toContain('/api/clientes/posibles-duplicados?');
    expect(url).toContain('nombres=Ana&apellidos=Prueba');
    expect(url).toContain('telefono=3001234567');
    expect(url).toContain('excluir=9');
  });

  it('HU-040 · sólo hay datos para buscar con nombre completo, documento, teléfono o correo', () => {
    const vacio = clienteVacio('Persona');
    expect(hayDatosParaDuplicados({ ...vacio, nombres: 'Ana' })).toBe(false);
    expect(hayDatosParaDuplicados({ ...vacio, telefono: '300 12' })).toBe(false);
    expect(hayDatosParaDuplicados({ ...vacio, nombres: 'Ana', apellidos: 'Prueba' })).toBe(true);
    expect(hayDatosParaDuplicados({ ...vacio, documento: '79512' })).toBe(true);
    expect(hayDatosParaDuplicados({ ...vacio, telefono: '300 123 4567' })).toBe(true);
    expect(hayDatosParaDuplicados({ ...vacio, correo: 'a@b.co' })).toBe(true);
  });

  it('borradores: listar, actualizar y descartar', async () => {
    await listarBorradores();
    await actualizarBorrador(5, persona(), false);
    vi.mocked(fetch).mockResolvedValueOnce(respuesta(204, null));
    await descartarBorrador(5);

    expect(llamada(0)[0]).toBe('/api/clientes/borradores');
    expect(llamada(1)[0]).toBe('/api/clientes/borradores/5');
    expect(llamada(1)[1]).toMatchObject({ method: 'PUT' });
    expect(JSON.parse(llamada(1)[1]!.body as string)).toMatchObject({ borrador: false });
    expect(llamada(2)[1]).toMatchObject({ method: 'DELETE' });
  });
});
