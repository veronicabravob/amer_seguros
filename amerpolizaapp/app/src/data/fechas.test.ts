import { describe, expect, it } from 'vitest';
import { fechaCorta } from './fechas';

describe('fechaCorta', () => {
  it('usa el formato del prototipo', () => {
    expect(fechaCorta('2025-09-02T12:00:00')).toBe('02 Sep 2025');
    expect(fechaCorta('2026-11-10T08:30:00')).toBe('10 Nov 2026');
  });

  it('devuelve vacío con una fecha inválida', () => {
    expect(fechaCorta('no es fecha')).toBe('');
  });
});
