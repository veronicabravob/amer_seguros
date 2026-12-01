/** HU-047 — estado, URL y resumen de los filtros de selección múltiple. */

import { describe, expect, it } from 'vitest';
import {
  alternarChip,
  claveDe,
  contarActivos,
  enConsulta,
  escribirSeleccion,
  filtrarOpciones,
  id,
  leerSeleccion,
  normalizar,
  normalizarSeleccion,
  resumen,
  texto,
  todos,
  unoDe,
  type Opcion,
} from './seleccion';

const RAMOS: Opcion[] = [
  { valor: 1, etiqueta: 'Autos' },
  { valor: 2, etiqueta: 'Vida Grupo' },
  { valor: 3, etiqueta: 'Hogar' },
];
const TEXTOS_RAMO = { todos: 'Todos los ramos', plural: 'ramos' };
const TEXTOS_ASEG = { todos: 'Todas las aseguradoras', plural: 'aseguradoras' };

describe('leerSeleccion', () => {
  it('lee un solo valor como antes de HU-047', () => {
    expect(leerSeleccion(new URLSearchParams('ramo=5'), 'ramo', id)).toEqual({ valores: [5], excluir: false });
  });

  it('lee la clave repetida y la separada por comas, sin repetidos ni inválidos', () => {
    const p = new URLSearchParams('ramo=1&ramo=2,3&ramo=2&ramo=x&ramo=0');
    expect(leerSeleccion(p, 'ramo', id).valores).toEqual([1, 2, 3]);
  });

  it('con _excluir queda en modo excluir', () => {
    const p = new URLSearchParams('ramo_excluir=4');
    expect(leerSeleccion(p, 'ramo', id)).toEqual({ valores: [4], excluir: true });
  });

  it('valida los valores de un conjunto fijo', () => {
    const p = new URLSearchParams('estado=vigente,raro&estado=vencida');
    expect(leerSeleccion(p, 'estado', unoDe(['vigente', 'vencida'] as const)).valores).toEqual(['vigente', 'vencida']);
  });

  it('no parte por comas el texto libre', () => {
    const p = new URLSearchParams();
    p.append('ciudad', 'Bogotá, D.C.');
    expect(leerSeleccion(p, 'ciudad', texto).valores).toEqual(['Bogotá, D.C.']);
  });
});

describe('escribirSeleccion y enConsulta', () => {
  it('escribe la clave repetida y la lee igual (ida y vuelta)', () => {
    const p = new URLSearchParams();
    escribirSeleccion(p, 'ramo', { valores: [1, 2], excluir: false });
    escribirSeleccion(p, 'aseguradora', { valores: [7], excluir: true });
    escribirSeleccion(p, 'vendedor', todos());
    expect(p.toString()).toBe('ramo=1&ramo=2&aseguradora_excluir=7');
    expect(leerSeleccion(p, 'aseguradora', id)).toEqual({ valores: [7], excluir: true });
  });

  it('arma la consulta al API con la misma convención', () => {
    expect(enConsulta('ramo', { valores: [1, 2], excluir: false })).toEqual({ ramo: [1, 2] });
    expect(enConsulta('ramo', { valores: [3], excluir: true })).toEqual({ ramo_excluir: [3] });
    expect(enConsulta('ramo', todos())).toEqual({});
  });

  it('da una clave estable para las dependencias', () => {
    expect(claveDe({ valores: [1, 2], excluir: false })).not.toBe(claveDe({ valores: [1, 2], excluir: true }));
  });
});

describe('resumen', () => {
  it.each([
    [todos(), 'Todos los ramos'],
    [{ valores: [1], excluir: false }, 'Autos'],
    [{ valores: [1, 2, 3], excluir: false }, '3 ramos'],
    [{ valores: [2], excluir: true }, 'Todos menos Vida Grupo'],
    [{ valores: [2, 3], excluir: true }, 'Todos menos 2'],
  ])('%j → %s', (s, esperado) => {
    expect(resumen(s, RAMOS, TEXTOS_RAMO)).toBe(esperado);
  });

  it('concuerda en femenino', () => {
    expect(resumen({ valores: [1, 2], excluir: true }, [], TEXTOS_ASEG)).toBe('Todas menos 2');
  });
});

describe('búsqueda y normalización', () => {
  it('busca sin tildes ni mayúsculas', () => {
    expect(normalizar('  Bogotá  D.C. ')).toBe('bogota d.c.');
    const ciudades: Opcion<string>[] = [{ valor: 'Bogotá', etiqueta: 'Bogotá' }, { valor: 'Tunja', etiqueta: 'Tunja' }];
    expect(filtrarOpciones(ciudades, 'BOGOTA').map((o) => o.valor)).toEqual(['Bogotá']);
    expect(filtrarOpciones(ciudades, '')).toHaveLength(2);
  });

  it('incluir todas las opciones es «Todos»; excluirlas todas se respeta', () => {
    expect(normalizarSeleccion({ valores: [1, 2, 3], excluir: false }, RAMOS)).toEqual(todos());
    expect(normalizarSeleccion({ valores: [1, 2, 3], excluir: true }, RAMOS).valores).toHaveLength(3);
    expect(normalizarSeleccion({ valores: [], excluir: true }, RAMOS)).toEqual(todos());
    // Con una sola opción, elegirla es explícito.
    expect(normalizarSeleccion({ valores: [1], excluir: false }, RAMOS.slice(0, 1)).valores).toEqual([1]);
  });

  it('cuenta los filtros activos', () => {
    expect(contarActivos(todos(), { valores: [1], excluir: true }, { valores: ['a'], excluir: false })).toBe(2);
  });
});

describe('alternarChip (chips de varios a la vez)', () => {
  it('suma, quita y vuelve a «Todos»', () => {
    let activos = alternarChip<string>([], 'vigente', 'todas');
    expect(activos).toEqual(['vigente']);
    activos = alternarChip(activos, 'vencida', 'todas');
    expect(activos).toEqual(['vigente', 'vencida']);
    activos = alternarChip(activos, 'vigente', 'todas');
    expect(activos).toEqual(['vencida']);
    expect(alternarChip(activos, 'todas', 'todas')).toEqual([]);
  });
});
