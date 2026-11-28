/** HU-024 — funciones puras de la selección múltiple y del resultado parcial. */

import { describe, expect, it } from 'vitest';
import {
  CLIENTES,
  POLIZAS,
  VACIA,
  alternar,
  cantidad,
  idsSeleccionados,
  marcarTodas,
  resumirResultado,
  textoSeleccion,
  todasMarcadas,
} from './seleccion';

describe('HU-024 · selección', () => {
  it('CA-1 · alternar marca y desmarca sin mutar la selección anterior', () => {
    const una = alternar(VACIA, 4);
    const dos = alternar(una, 7);
    expect([...dos]).toEqual([4, 7]);
    expect([...alternar(dos, 4)]).toEqual([7]);
    expect(una.size).toBe(1);
    expect(VACIA.size).toBe(0);
  });

  it('CA-2 · marcar todas toma sólo los ids visibles de la página', () => {
    const sel = marcarTodas([1, 2, 3]);
    expect([...sel]).toEqual([1, 2, 3]);
    expect(todasMarcadas(sel, [1, 2, 3])).toBe(true);
    expect(todasMarcadas(sel, [1, 2, 3, 4])).toBe(false);
  });

  it('una página vacía nunca está "toda marcada"', () => {
    expect(todasMarcadas(VACIA, [])).toBe(false);
  });

  it('los ids salen en el orden del listado y los ajenos al final', () => {
    const sel = new Set([9, 3, 1]);
    expect(idsSeleccionados(sel, [1, 2, 3])).toEqual([1, 3, 9]);
    expect(idsSeleccionados(sel)).toEqual([9, 3, 1]);
  });

  it('CA-1 · textos de conteo en singular y plural, femenino y masculino', () => {
    expect(textoSeleccion(3, POLIZAS)).toBe('3 seleccionadas');
    expect(textoSeleccion(1, POLIZAS)).toBe('1 seleccionada');
    expect(textoSeleccion(0, POLIZAS)).toBe('0 seleccionadas');
    expect(textoSeleccion(2, CLIENTES)).toBe('2 seleccionados');
    expect(textoSeleccion(1, CLIENTES)).toBe('1 seleccionado');
    expect(cantidad(1, POLIZAS)).toBe('1 póliza');
    expect(cantidad(5, CLIENTES)).toBe('5 clientes');
  });
});

describe('HU-024 · CA-5 resultado parcial', () => {
  const resultados = [
    { id: 1, ok: true, motivo: null },
    { id: 2, ok: false, motivo: 'El cliente no autorizó el tratamiento de datos' },
    { id: 3, ok: true, motivo: null },
    { id: 4, ok: false, motivo: null },
  ];

  it('cuenta procesados y fallidos con el motivo y el nombre de cada uno', () => {
    const r = resumirResultado(resultados, POLIZAS, (id) => (id === 2 ? 'AUT-4451-08' : undefined));
    expect(r.procesados).toBe(2);
    expect(r.fallidos).toBe(2);
    expect(r.texto).toBe('2 procesadas · 2 no procesadas');
    expect(r.fallos).toEqual([
      { id: 2, nombre: 'AUT-4451-08', motivo: 'El cliente no autorizó el tratamiento de datos' },
      { id: 4, nombre: '#4', motivo: 'Sin motivo' },
    ]);
  });

  it('sin fallos sólo dice cuántos se procesaron', () => {
    expect(resumirResultado([{ id: 1, ok: true, motivo: null }], CLIENTES).texto).toBe('1 cliente procesado');
    expect(resumirResultado(resultados.slice(0, 1).concat(resultados[2]), POLIZAS).texto).toBe('2 pólizas procesadas');
  });

  it('singular en un fallo', () => {
    expect(resumirResultado([{ id: 1, ok: false, motivo: 'x' }], CLIENTES).texto).toBe('0 procesados · 1 no procesado');
  });
});
