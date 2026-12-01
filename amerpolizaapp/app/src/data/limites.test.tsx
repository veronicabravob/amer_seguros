/**
 * HU-048 — límites de entrada en los formularios.
 *
 * `limites.ts` lo genera el backend (`manage.py limites_frontend`) desde los esquemas del API y
 * pytest verifica que coincide; aquí se comprueba su forma y que las pantallas lo aplican.
 */

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import * as sedes from '../api/sedes';
import SedesPage from '../pages/config/SedesPage';
import { ANIO_MAXIMO, ANIO_MINIMO, DIGITOS_CONTEO, LIMITE_BUSQUEDA, LIMITES } from './limites';

vi.mock('../api/sedes', () => ({
  listarSedes: vi.fn(),
  crearSede: vi.fn(),
  editarSede: vi.fn(),
  eliminarSede: vi.fn(),
  marcarSedePrincipal: vi.fn(),
}));

describe('limites', () => {
  it('tiene un máximo entero positivo para cada campo de cada formulario', () => {
    const valores = Object.values(LIMITES).flatMap((campos) => Object.values(campos) as number[]);
    expect(valores.length).toBeGreaterThan(30);
    expect(valores.every((v) => Number.isInteger(v) && v > 0)).toBe(true);
  });

  it('coincide con las columnas que conoce el API', () => {
    expect(LIMITES.cliente.documento).toBe(20);
    expect(LIMITES.cliente.observaciones).toBe(2000);
    expect(LIMITES.sede.nombre).toBe(80);
    expect(LIMITES.poliza.numero).toBe(40);
    expect(LIMITES.catalogo.nombre).toBe(120);
    expect(LIMITE_BUSQUEDA).toBe(100);
    expect([ANIO_MINIMO, ANIO_MAXIMO]).toEqual([1900, 2100]);
    expect(DIGITOS_CONTEO).toBe(6);
  });

  it('la pantalla de sedes no deja escribir más de lo que admite el API', async () => {
    vi.mocked(sedes.listarSedes).mockResolvedValue([]);
    render(
      <MemoryRouter>
        <SedesPage />
      </MemoryRouter>,
    );

    expect(screen.getByTestId('sede-buscador')).toHaveAttribute('maxLength', String(LIMITE_BUSQUEDA));
    await userEvent.click(screen.getByTestId('btn-crear-sede'));
    expect(screen.getByTestId('sede-nombre')).toHaveAttribute('maxLength', '80');
    expect(screen.getByTestId('sede-correo')).toHaveAttribute('maxLength', '254');
    expect(screen.getByTestId('sede-direccion')).toHaveAttribute('maxLength', '160');
  });
});
