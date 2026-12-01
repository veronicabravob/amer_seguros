/** HU-047 — caché de las opciones de los filtros. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import { VIGENCIA_MS, enCache, vaciarCache } from './cache';

afterEach(() => vaciarCache());

describe('enCache', () => {
  it('pide una sola vez mientras está vigente y vuelve a pedir después', async () => {
    let ahora = 1_000;
    const pedir = vi.fn().mockResolvedValue(['Allianz']);
    await enCache('aseguradoras', pedir, () => ahora);
    await enCache('aseguradoras', pedir, () => ahora);
    expect(pedir).toHaveBeenCalledTimes(1);

    ahora += VIGENCIA_MS + 1;
    await enCache('aseguradoras', pedir, () => ahora);
    expect(pedir).toHaveBeenCalledTimes(2);
  });

  it('no guarda un fallo', async () => {
    const pedir = vi.fn().mockRejectedValueOnce(new Error('sin red')).mockResolvedValue([1]);
    await expect(enCache('ramos', pedir)).rejects.toThrow('sin red');
    await expect(enCache('ramos', pedir)).resolves.toEqual([1]);
  });

  it('se vacía al cerrar sesión', async () => {
    const pedir = vi.fn().mockResolvedValue([]);
    await enCache('x', pedir);
    vaciarCache();
    await enCache('x', pedir);
    expect(pedir).toHaveBeenCalledTimes(2);
  });
});
