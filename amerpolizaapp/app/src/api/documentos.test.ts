/** HU-032 — utilidades de los documentos obligatorios de la póliza. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  alternarDocumento,
  campoDocumento,
  DOCUMENTOS_EXIGIBLES,
  documentosAdicionales,
  documentosFaltantes,
  documentosRequeridos,
  etiquetaDocumento,
  listaLegible,
  type DocumentoRequerido,
} from './documentos';

const REQUERIDOS: DocumentoRequerido[] = [
  { tipo: 'poliza', etiqueta: 'Póliza', origen: 'cargar' },
  { tipo: 'tarjeta_propiedad', etiqueta: 'Tarjeta de propiedad', origen: 'poliza_anterior' },
  { tipo: 'cedula', etiqueta: 'Cédula', origen: 'cargar' },
];

afterEach(() => vi.unstubAllGlobals());

describe('api/documentos', () => {
  it('lista legible en español', () => {
    expect(listaLegible([])).toBe('');
    expect(listaLegible([{ etiqueta: 'Póliza' }])).toBe('Póliza');
    expect(listaLegible(REQUERIDOS)).toBe('Póliza, Tarjeta de propiedad y Cédula');
  });

  it('faltan los que se cargan y no tienen archivo', () => {
    const pdf = new File(['%PDF'], 'poliza.pdf');
    expect(documentosFaltantes(REQUERIDOS, {}).map((d) => d.tipo)).toEqual(['poliza', 'cedula']);
    expect(documentosFaltantes(REQUERIDOS, { poliza: pdf, cedula: null }).map((d) => d.tipo)).toEqual(['cedula']);
  });

  it('alterna documentos conservando el orden de la lista fija', () => {
    expect(alternarDocumento([], 'cedula')).toEqual(['cedula']);
    expect(alternarDocumento(['cedula'], 'poliza')).toEqual(['poliza', 'cedula']);
    expect(alternarDocumento(['poliza', 'cedula'], 'poliza')).toEqual(['cedula']);
  });

  it('HU-044 · el contrato es adicional salvo que la línea lo exija', () => {
    expect(documentosAdicionales(REQUERIDOS)).toEqual([{ tipo: 'contrato', etiqueta: 'Contrato', origen: 'cargar' }]);
    expect(documentosAdicionales([{ tipo: 'contrato', etiqueta: 'Contrato', origen: 'cargar' }])).toEqual([]);
    expect(DOCUMENTOS_EXIGIBLES.map((d) => d.valor)).toEqual(['poliza', 'tarjeta_propiedad', 'cedula', 'contrato']);
    expect(alternarDocumento(['contrato'], 'poliza')).toEqual(['poliza', 'contrato']);
  });

  it('etiquetas y campos del multipart', () => {
    expect(etiquetaDocumento('tarjeta_propiedad')).toBe('Tarjeta de propiedad');
    expect(etiquetaDocumento('desconocido')).toBe('desconocido');
    expect(campoDocumento('cedula')).toBe('documento_cedula');
  });

  it('consulta los documentos requeridos del ramo, el cliente y la póliza de origen', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => [] } as Response);
    vi.stubGlobal('fetch', fetchMock);
    await documentosRequeridos({ ramo: 10, cliente: 4, origen: null });
    await documentosRequeridos({ ramo: 10, cliente: 4, origen: 7 });
    const urls = fetchMock.mock.calls.map(([url]) => url);
    expect(urls).toEqual([
      '/api/polizas/documentos-requeridos?ramo=10&cliente=4',
      '/api/polizas/documentos-requeridos?ramo=10&cliente=4&origen=7',
    ]);
  });
});
