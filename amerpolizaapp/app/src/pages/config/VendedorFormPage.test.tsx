/** HU-017 — formulario de vendedores (CA-1, CA-2, CA-3, CA-4, CA-5 y estado). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as sedes from '../../api/sedes';
import * as api from '../../api/vendedores';
import VendedorFormPage from './VendedorFormPage';
import { VENDEDOR as EXISTENTE } from '../../test/vendedor';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';

vi.mock('../../api/sedes', () => ({ listarSedes: vi.fn() }));
vi.mock('../../api/vendedores', async (original) => ({
  ...(await original<typeof import('../../api/vendedores')>()),
  obtenerVendedor: vi.fn(),
  crearVendedor: vi.fn(),
  editarVendedor: vi.fn(),
  cambiarEstadoVendedor: vi.fn(),
}));

const SEDE = {
  id: 2,
  nombre: 'Tunja',
  correo: 'tunja@amerseguros.com',
  telefono: '',
  direccion: '',
  ciudad: 'Tunja',
  es_principal: false,
  usuarios: 1,
  creado_en: '2026-11-10T10:00:00Z',
};

function montar(ruta = '/configuracion/vendedores/nuevo', rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/configuracion/vendedores/nuevo" element={<VendedorFormPage />} />
          <Route path="/configuracion/vendedores" element={<div>listado</div>} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

async function llenarNatural() {
  await userEvent.type(screen.getByTestId('campo-nombre'), 'Álvaro Rueda');
  await userEvent.type(screen.getByTestId('campo-documento'), '1.098.100.201');
  await screen.findByRole('option', { name: 'Tunja' });
  await userEvent.selectOptions(screen.getByTestId('campo-sede_id'), '2');
  await userEvent.type(screen.getByTestId('campo-pct_comision'), '10');
}

beforeEach(() => {
  vi.mocked(sedes.listarSedes).mockReset().mockResolvedValue([SEDE]);
  vi.mocked(api.obtenerVendedor).mockReset().mockResolvedValue(EXISTENTE);
  vi.mocked(api.crearVendedor).mockReset().mockResolvedValue(EXISTENTE);
  vi.mocked(api.editarVendedor).mockReset().mockResolvedValue(EXISTENTE);
  vi.mocked(api.cambiarEstadoVendedor).mockReset();
});

describe('alta', () => {
  it('HU-017 RN-3 · sin datos marca los obligatorios y no llama al API', async () => {
    montar();
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    for (const campo of ['nombre', 'documento', 'sede_id', 'pct_comision']) {
      expect(screen.getByTestId(`error-${campo}`)).toHaveTextContent('Este campo es obligatorio');
    }
    expect(api.crearVendedor).not.toHaveBeenCalled();
  });

  it('HU-017 CA-1 · crea un vendedor natural y vuelve al listado', async () => {
    montar();
    await llenarNatural();
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    await screen.findByText('listado');
    const enviado = vi.mocked(api.crearVendedor).mock.calls[0][0];
    expect(api.cuerpoDe(enviado)).toMatchObject({
      nombre: 'Álvaro Rueda',
      documento: '1.098.100.201',
      sede_id: 2,
      pct_comision: '10',
      base_comision: 'prima_neta',
      es_agencia: false,
    });
  });

  it('HU-017 RN-1 · porcentaje fuera de rango', async () => {
    montar();
    await llenarNatural();
    await userEvent.type(screen.getByTestId('campo-pct_retencion_ica'), '{selectall}101');
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    expect(screen.getByTestId('error-pct_retencion_ica')).toHaveTextContent('entre 0 y 100');
    expect(api.crearVendedor).not.toHaveBeenCalled();
  });

  it('HU-017 CA-2 · el documento repetido se muestra junto al campo', async () => {
    vi.mocked(api.crearVendedor).mockRejectedValue(
      new ApiError(409, {
        codigo: 'documento_duplicado',
        mensaje: 'Ya existe un vendedor con este documento',
        campo: 'documento',
      }),
    );
    montar();
    await llenarNatural();
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    expect(await screen.findByTestId('error-documento')).toHaveTextContent(
      'Ya existe un vendedor con este documento',
    );
  });

  it('un error sin campo se muestra arriba', async () => {
    vi.mocked(api.crearVendedor).mockRejectedValue(new ApiError(500, { mensaje: 'Falla' }));
    montar();
    await llenarNatural();
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    expect(await screen.findByTestId('vendedor-error')).toHaveTextContent('Falla');
  });

  it('HU-017 CA-3 · Jurídica pasa a NIT y habilita "Es agencia"', async () => {
    montar();
    const agencia = screen.getByTestId('switch-es-agencia');
    expect(agencia).toHaveAttribute('aria-disabled', 'true');

    await userEvent.selectOptions(screen.getByTestId('campo-tipo_persona'), 'Jurídica');

    expect(screen.getByTestId('campo-tipo_documento')).toHaveValue('NIT');
    expect(agencia).not.toHaveAttribute('aria-disabled');
    await userEvent.click(agencia);
    expect(agencia).toHaveAttribute('aria-checked', 'true');

    // Volver a Natural apaga la marca y saca el NIT.
    await userEvent.selectOptions(screen.getByTestId('campo-tipo_persona'), 'Natural');
    expect(agencia).toHaveAttribute('aria-checked', 'false');
    expect(screen.getByTestId('campo-tipo_documento')).toHaveValue('C.C.');
  });

  it('HU-017 CA-4 · elige la base de cálculo', async () => {
    montar();
    await llenarNatural();
    await userEvent.selectOptions(screen.getByTestId('campo-base_comision'), 'agencia_con_deducciones');
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    await screen.findByText('listado');
    expect(vi.mocked(api.crearVendedor).mock.calls[0][0].base_comision).toBe('agencia_con_deducciones');
  });

  it('HU-017 CA-5 · define porcentajes por año y valida repetidos', async () => {
    montar();
    await llenarNatural();
    await userEvent.click(screen.getByTestId('switch-comisiones-por-anio'));
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));
    expect(screen.getByTestId('error-comisiones_anuales')).toHaveTextContent('al menos un año');

    await userEvent.click(screen.getByTestId('btn-agregar-anio'));
    await userEvent.click(screen.getByTestId('btn-agregar-anio'));
    expect(screen.getAllByTestId('vendedor-anio-fila')).toHaveLength(2);
    expect(screen.getByTestId('campo-anio-1')).toHaveValue('2');
    await userEvent.clear(screen.getByTestId('campo-anio-1'));
    await userEvent.type(screen.getByTestId('campo-anio-1'), '1');
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));
    expect(screen.getByTestId('error-anio-1')).toHaveTextContent('una sola vez');

    await userEvent.click(screen.getByRole('button', { name: 'Quitar el año de la fila 2' }));
    await userEvent.clear(screen.getByTestId('campo-pct-0'));
    await userEvent.type(screen.getByTestId('campo-pct-0'), '12,5');
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    await screen.findByText('listado');
    expect(api.cuerpoDe(vi.mocked(api.crearVendedor).mock.calls[0][0]).comisiones_anuales).toEqual([
      { anio: 1, pct: '12.5' },
    ]);
  });
});

describe('edición', () => {
  it('precarga el vendedor con sus años y guarda los cambios', async () => {
    montar('/configuracion/vendedores/nuevo?id=7');

    expect(await screen.findByDisplayValue('Jair Suescún')).toBeInTheDocument();
    expect(screen.getAllByTestId('vendedor-anio-fila')).toHaveLength(2);
    expect(screen.getByTestId('vendedor-cuenta')).toHaveTextContent('Carlos Rincón');
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    await screen.findByText('listado');
    expect(api.editarVendedor).toHaveBeenCalledWith(7, expect.objectContaining({ usuario_id: 4 }), true);
  });

  it('HU-049 D5 · el Técnico edita sin ver el esquema de comisión y no lo envía', async () => {
    vi.mocked(api.obtenerVendedor).mockResolvedValue({
      ...EXISTENTE,
      pct_comision: null,
      base_comision: null,
      base_comision_texto: null,
      comisiones_por_anio: null,
      comisiones_anuales: null,
    });
    montar('/configuracion/vendedores/nuevo?id=7', 'Técnico');

    expect(await screen.findByDisplayValue('Jair Suescún')).toBeInTheDocument();
    expect(screen.queryByTestId('campo-pct_comision')).toBeNull();
    expect(screen.queryByTestId('campo-base_comision')).toBeNull();
    expect(screen.queryByTestId('switch-comisiones-por-anio')).toBeNull();
    expect(screen.getByTestId('campo-pct_retencion')).toBeInTheDocument();
    await userEvent.click(screen.getByTestId('btn-guardar-vendedor'));

    await screen.findByText('listado');
    const [, formulario, veComisiones] = vi.mocked(api.editarVendedor).mock.calls[0];
    expect(veComisiones).toBe(false);
    const cuerpo = api.cuerpoDe(formulario, false);
    expect(cuerpo).not.toHaveProperty('pct_comision');
    expect(cuerpo).not.toHaveProperty('comisiones_anuales');
    expect(cuerpo).toMatchObject({ nombre: 'Jair Suescún', usuario_id: 4 });
  });

  it('HU-017 D6 · desactiva y reactiva', async () => {
    vi.mocked(api.cambiarEstadoVendedor).mockResolvedValueOnce({ ...EXISTENTE, activo: false });
    montar('/configuracion/vendedores/nuevo?id=7');
    await screen.findByDisplayValue('Jair Suescún');

    await userEvent.click(screen.getByTestId('btn-estado-vendedor'));

    await waitFor(() => expect(screen.getByTestId('btn-estado-vendedor')).toHaveTextContent('Activar'));
    expect(screen.getByTestId('vendedor-subtitulo')).toHaveTextContent('inactivo');
    expect(api.cambiarEstadoVendedor).toHaveBeenCalledWith(7, false);

    vi.mocked(api.cambiarEstadoVendedor).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Sin red' }));
    await userEvent.click(screen.getByTestId('btn-estado-vendedor'));
    expect(await screen.findByTestId('vendedor-error')).toHaveTextContent('Sin red');
  });

  it('un vendedor que no existe muestra el error', async () => {
    vi.mocked(api.obtenerVendedor).mockRejectedValue(new ApiError(404, { mensaje: 'El recurso solicitado no existe' }));
    montar('/configuracion/vendedores/nuevo?id=99');

    expect(await screen.findByTestId('vendedor-error')).toHaveTextContent('no existe');
  });
});
