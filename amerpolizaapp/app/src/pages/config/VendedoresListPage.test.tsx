/** HU-017 — listado de vendedores (CA-1, CA-4, CA-6, D6). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/vendedores';
import VendedoresListPage from './VendedoresListPage';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import { VENDEDOR as EXISTENTE } from '../../test/vendedor';

vi.mock('../../api/vendedores', async (original) => ({
  ...(await original<typeof import('../../api/vendedores')>()),
  listarVendedores: vi.fn(),
}));

const AGENCIA: api.VendedorApi = {
  ...EXISTENTE,
  id: 8,
  nombre: 'AMER Consultoría',
  tipo_persona: 'Jurídica',
  tipo_documento: 'NIT',
  documento: '901.900.100-9',
  es_agencia: true,
  comisiones_por_anio: false,
  pct_comision: '100.00',
  sede: 'Duitama',
};

function montar(rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={['/configuracion/vendedores']}>
        <Routes>
          <Route path="/configuracion/vendedores" element={<VendedoresListPage />} />
          <Route path="/configuracion/vendedores/nuevo" element={<div>formulario</div>} />
          <Route path="/configuracion" element={<div>panel</div>} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.listarVendedores)
    .mockReset()
    .mockResolvedValue({ resultados: [EXISTENTE, AGENCIA], conteos: { activos: 2, inactivos: 1 } });
});

describe('VendedoresListPage', () => {
  it('HU-017 CA-1 / CA-4 · muestra el esquema de cada vendedor', async () => {
    montar();

    const filas = await screen.findAllByTestId('vendedor-fila');
    expect(filas).toHaveLength(2);
    expect(filas[0]).toHaveTextContent('Jair Suescún');
    expect(screen.getAllByTestId('vendedor-comision')[0]).toHaveTextContent('10% · por año');
    expect(screen.getAllByTestId('vendedor-base')[0]).toHaveTextContent('Comisión agencia sin deducciones');
    expect(screen.getAllByTestId('vendedor-agencia')[1]).toHaveClass('ag-yes');
    expect(screen.getByTestId('tab-activos')).toHaveTextContent('2');
    expect(screen.getByTestId('tab-inactivos')).toHaveTextContent('1');
    expect(api.listarVendedores).toHaveBeenLastCalledWith({ q: '', activo: true }, expect.anything());
  });

  it('HU-049 D5 · Cobros no ve el porcentaje ni la base de comisión', async () => {
    montar('Cobros');

    expect(await screen.findAllByTestId('vendedor-fila')).toHaveLength(2);
    expect(screen.queryByTestId('vendedor-comision')).toBeNull();
    expect(screen.queryByTestId('vendedor-base')).toBeNull();
    expect(screen.queryByText('% Comisión')).toBeNull();
  });

  it('HU-041 · la columna Cuenta muestra la cuenta enlazada o «Sin cuenta»', async () => {
    vi.mocked(api.listarVendedores).mockResolvedValue({
      resultados: [{ ...EXISTENTE, usuario_id: 3, usuario: 'Jair Suescún' }, { ...AGENCIA, usuario_id: null, usuario: null }],
      conteos: { activos: 2, inactivos: 0 },
    });
    montar();

    await screen.findAllByTestId('vendedor-fila');
    const cuentas = screen.getAllByTestId('vendedor-col-cuenta');
    expect(cuentas[0]).toHaveTextContent('Jair Suescún');
    expect(cuentas[1]).toHaveTextContent('Sin cuenta');
  });

  it('HU-017 CA-6 · busca por nombre o cédula en el API', async () => {
    montar();
    await screen.findAllByTestId('vendedor-fila');

    await userEvent.type(screen.getByTestId('vendedor-buscador'), '1192');

    await waitFor(() =>
      expect(api.listarVendedores).toHaveBeenLastCalledWith({ q: '1192', activo: true }, expect.anything()),
    );
  });

  it('HU-017 D6 · la pestaña Inactivos pide los inactivos', async () => {
    vi.mocked(api.listarVendedores).mockResolvedValue({ resultados: [], conteos: { activos: 2, inactivos: 0 } });
    montar();

    await userEvent.click(screen.getByTestId('tab-inactivos'));

    expect(await screen.findByTestId('vendedores-vacio')).toHaveTextContent('No hay vendedores inactivos');
    expect(api.listarVendedores).toHaveBeenLastCalledWith({ q: '', activo: false }, expect.anything());
  });

  it('sin coincidencias y editar', async () => {
    montar();
    await screen.findAllByTestId('vendedor-fila');
    vi.mocked(api.listarVendedores).mockResolvedValue({ resultados: [], conteos: { activos: 2, inactivos: 1 } });
    await userEvent.type(screen.getByTestId('vendedor-buscador'), 'zz');
    expect(await screen.findByTestId('vendedores-vacio')).toHaveTextContent('Ningún vendedor coincide');
  });

  it('el lápiz abre el formulario de edición', async () => {
    montar();
    await userEvent.click((await screen.findAllByTestId('vendedor-editar'))[0]);
    expect(await screen.findByText('formulario')).toBeInTheDocument();
  });

  it('un error ofrece reintentar', async () => {
    vi.mocked(api.listarVendedores).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Sin conexión' }));
    montar();

    expect(await screen.findByTestId('vendedores-error')).toHaveTextContent('Sin conexión');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findAllByTestId('vendedor-fila')).toHaveLength(2);
  });
});
