/** HU-003 RN-1 — retardo de 300 ms y mínimo de 2 caracteres. */

import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { textoAplicable, useBusquedaAplicada } from './useBusquedaAplicada';

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe('textoAplicable', () => {
  it('exige 2 caracteres sin contar los espacios de los extremos', () => {
    expect(textoAplicable('')).toBe('');
    expect(textoAplicable('a')).toBe('');
    expect(textoAplicable('  a  ')).toBe('');
    expect(textoAplicable('an')).toBe('an');
    expect(textoAplicable('  andina ')).toBe('andina');
  });
});

describe('useBusquedaAplicada', () => {
  it('aplica el texto 300 ms después de la última tecla', () => {
    const { result, rerender } = renderHook(({ texto }) => useBusquedaAplicada(texto), {
      initialProps: { texto: '' },
    });
    rerender({ texto: 'an' });
    act(() => vi.advanceTimersByTime(200));
    rerender({ texto: 'and' });
    act(() => vi.advanceTimersByTime(299));
    expect(result.current).toBe('');
    act(() => vi.advanceTimersByTime(1));
    expect(result.current).toBe('and');
  });

  it('con un solo carácter no aplica nada, y borrar también se aplica', () => {
    const { result, rerender } = renderHook(({ texto }) => useBusquedaAplicada(texto), {
      initialProps: { texto: 'andina' },
    });
    expect(result.current).toBe('andina');
    rerender({ texto: 'a' });
    act(() => vi.advanceTimersByTime(300));
    expect(result.current).toBe('');
  });
});
