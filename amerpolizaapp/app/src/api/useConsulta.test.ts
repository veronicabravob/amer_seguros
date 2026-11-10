/** Hook común de lectura del API: carga, error, datos y cancelación. */

import { act, renderHook, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from './client';
import { useConsulta } from './useConsulta';

describe('useConsulta', () => {
  it('empieza cargando y entrega los datos', async () => {
    const { result } = renderHook(() => useConsulta(async () => ['P-001'], []));

    expect(result.current.cargando).toBe(true);
    await waitFor(() => expect(result.current.cargando).toBe(false));
    expect(result.current.datos).toEqual(['P-001']);
    expect(result.current.error).toBeNull();
  });

  it('entrega el ApiError tal cual', async () => {
    const fallo = new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No existe' });
    const { result } = renderHook(() => useConsulta(() => Promise.reject(fallo), []));

    await waitFor(() => expect(result.current.cargando).toBe(false));
    expect(result.current.error).toBe(fallo);
    expect(result.current.datos).toBeNull();
  });

  it('envuelve un error cualquiera en ApiError', async () => {
    const { result } = renderHook(() =>
      useConsulta(() => Promise.reject(new Error('raro')), []),
    );

    await waitFor(() => expect(result.current.error).toBeInstanceOf(ApiError));
    expect(result.current.error?.message).toBe('raro');
  });

  it('cancela la petición al desmontar', () => {
    let senal: AbortSignal | undefined;
    const { unmount } = renderHook(() =>
      useConsulta((s) => {
        senal = s;
        return new Promise(() => {});
      }, []),
    );

    unmount();

    expect(senal?.aborted).toBe(true);
  });

  it('cancela la anterior y consulta de nuevo cuando cambian las dependencias', async () => {
    const senales: AbortSignal[] = [];
    const consultar = vi.fn((filtro: string, s: AbortSignal) => {
      senales.push(s);
      return Promise.resolve(filtro);
    });
    const { result, rerender } = renderHook(
      ({ filtro }) => useConsulta((s) => consultar(filtro, s), [filtro]),
      { initialProps: { filtro: 'vigente' } },
    );
    await waitFor(() => expect(result.current.datos).toBe('vigente'));

    rerender({ filtro: 'vencida' });

    await waitFor(() => expect(result.current.datos).toBe('vencida'));
    expect(senales[0].aborted).toBe(true);
    expect(consultar).toHaveBeenCalledTimes(2);
  });

  it('una respuesta vieja no pisa a la nueva', async () => {
    let resolverVieja: (v: string) => void = () => {};
    const { result, rerender } = renderHook(
      ({ filtro }) =>
        useConsulta(
          () =>
            filtro === 'viejo'
              ? new Promise<string>((r) => {
                  resolverVieja = r;
                })
              : Promise.resolve('nuevo'),
          [filtro],
        ),
      { initialProps: { filtro: 'viejo' } },
    );

    rerender({ filtro: 'nuevo' });
    await waitFor(() => expect(result.current.datos).toBe('nuevo'));
    await act(async () => resolverVieja('viejo'));

    expect(result.current.datos).toBe('nuevo');
  });

  it('recargar repite la consulta', async () => {
    const consultar = vi
      .fn<(s: AbortSignal) => Promise<string>>()
      .mockRejectedValueOnce(new ApiError(0, { codigo: 'sin_conexion', mensaje: 'x' }))
      .mockResolvedValueOnce('ok');
    const { result } = renderHook(() => useConsulta(consultar, []));
    await waitFor(() => expect(result.current.error).not.toBeNull());

    act(() => result.current.recargar());

    await waitFor(() => expect(result.current.datos).toBe('ok'));
    expect(result.current.error).toBeNull();
  });

  it('no consulta mientras no esté activa', async () => {
    const consultar = vi.fn(() => Promise.resolve(1));
    const { result } = renderHook(() => useConsulta(consultar, [], { activa: false }));

    await waitFor(() => expect(result.current.cargando).toBe(false));
    expect(consultar).not.toHaveBeenCalled();
  });
});
