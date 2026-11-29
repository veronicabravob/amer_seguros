/** HU-011 — edición del cliente (formulario) y cambio de estado (ficha). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/clientes';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import ClienteDetailPage from './ClienteDetailPage';
import ClienteFormPage from './ClienteFormPage';

vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  obtenerCliente: vi.fn(),
  polizasDelCliente: vi.fn(),
  actividadDelCliente: vi.fn(),
  editarCliente: vi.fn(),
  cambiarEstadoCliente: vi.fn(),
  validarDocumento: vi.fn(),
  posiblesDuplicados: vi.fn(),
}));

function ficha(extra: Partial<api.ClienteFicha> = {}): api.ClienteFicha {
  return {
    ...api.clienteVacio('Persona'),
    id: 4,
    tipo: 'Persona',
    nombre: 'Ana Prueba',
    nombres: 'Ana',
    apellidos: 'Prueba',
    documento: '52.111.222',
    telefono: '+57 310 000 0001',
    correo: 'ana@correo.co',
    fecha_nacimiento: null,
    ingreso_mensual: null,
    patrimonio: null,
    autoriza_datos_en: null,
    autoriza_datos_por: null,
    estado: 'Cliente',
    es_borrador: false,
    creado_en: '2026-11-10T10:00:00-05:00',
    actualizado_en: '2026-11-10T10:00:00-05:00',
    polizas: 0,
    ...extra,
  };
}

function Ruta() {
  const { pathname } = useLocation();
  return <span data-testid="ruta">{pathname}</span>;
}

function montar(ruta: string, rol = 'Asesor comercial') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Ruta />
        <Routes>
          <Route path="/clientes/:id" element={<ClienteDetailPage />} />
          <Route path="/clientes/:id/editar" element={<ClienteFormPage />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerCliente).mockReset().mockResolvedValue(ficha());
  vi.mocked(api.polizasDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(api.actividadDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(api.editarCliente).mockReset().mockResolvedValue(ficha());
  vi.mocked(api.cambiarEstadoCliente).mockReset();
  vi.mocked(api.validarDocumento)
    .mockReset()
    .mockResolvedValue({ disponible: true, documento: '52.111.222', mensaje: '' });
});

describe('formulario en modo edición', () => {
  it('CA-1 · carga los datos, guarda los cambios y vuelve a la ficha', async () => {
    montar('/clientes/4/editar');

    const telefono = await screen.findByTestId('campo-telefono');
    expect(telefono).toHaveValue('+57 310 000 0001');
    expect(screen.getByText('Editar cliente')).toBeInTheDocument();
    expect(screen.queryByTestId('btn-guardar-borrador')).toBeNull();
    await userEvent.clear(telefono);
    await userEvent.type(telefono, '+57 320 555 0101');
    await userEvent.click(screen.getByTestId('btn-guardar-cliente'));

    await waitFor(() => expect(api.editarCliente).toHaveBeenCalled());
    const [id, valores] = vi.mocked(api.editarCliente).mock.calls[0];
    expect(id).toBe(4);
    expect(valores).toMatchObject({ telefono: '+57 320 555 0101', nombres: 'Ana' });
    await waitFor(() => expect(screen.getByTestId('ruta')).toHaveTextContent(/^\/clientes\/4$/));
    expect(api.posiblesDuplicados).not.toHaveBeenCalled(); // HU-040: sólo en el alta
  });

  it('CA-2 · con pólizas emitidas el documento no se edita', async () => {
    vi.mocked(api.obtenerCliente).mockResolvedValue(ficha({ polizas: 2 }));
    montar('/clientes/4/editar');

    expect(await screen.findByTestId('campo-documento')).toBeDisabled();
    expect(screen.getByTestId('campo-tipo_documento')).toBeDisabled();
    expect(screen.getByTestId('documento-bloqueado')).toHaveTextContent('corrección administrativa');
  });

  it('CA-2 · el 409 del API se muestra en el documento', async () => {
    vi.mocked(api.editarCliente).mockRejectedValue(
      new ApiError(409, {
        codigo: 'documento_con_polizas',
        mensaje: 'No se puede cambiar el documento: el cliente tiene 1 póliza emitida.',
        campo: 'documento',
      }),
    );
    montar('/clientes/4/editar');
    await screen.findByTestId('campo-documento');

    await userEvent.click(screen.getByTestId('btn-guardar-cliente'));

    expect(await screen.findByTestId('error-documento')).toHaveTextContent('1 póliza emitida');
  });

  it('la validación del documento excluye al propio cliente', async () => {
    montar('/clientes/4/editar');
    const documento = await screen.findByTestId('campo-documento');

    await userEvent.click(documento);
    await userEvent.tab();

    await waitFor(() => expect(api.validarDocumento).toHaveBeenCalledWith('C.C.', '52.111.222', 4));
  });

  it('cancelar con cambios pide confirmación y vuelve a la ficha', async () => {
    montar('/clientes/4/editar');
    await userEvent.type(await screen.findByTestId('campo-direccion'), 'Cra 1');

    await userEvent.click(screen.getByTestId('btn-cancelar-cliente'));
    await userEvent.click(screen.getByTestId('btn-descartar-cambios'));

    expect(screen.getByTestId('ruta')).toHaveTextContent(/^\/clientes\/4$/);
  });

  it('un cliente inexistente muestra el error', async () => {
    vi.mocked(api.obtenerCliente).mockRejectedValue(new ApiError(404, {}));
    montar('/clientes/99/editar');

    expect(await screen.findByTestId('cliente-form-error')).toHaveTextContent('Cliente no encontrado');
  });
});

describe('ficha: edición y estado', () => {
  it('el botón Editar lleva al formulario', async () => {
    montar('/clientes/4');

    await userEvent.click(await screen.findByTestId('btn-editar-cliente'));

    expect(screen.getByTestId('ruta')).toHaveTextContent('/clientes/4/editar');
  });

  it.each([
    ['Prospecto', 'Marcar como cliente', 'Cliente'],
    ['Cliente', 'Inactivar', 'Inactivo'],
    ['Inactivo', 'Reactivar', 'Cliente'],
  ] as const)('RN-1 · %s ofrece "%s"', async (estado, accion, destino) => {
    vi.mocked(api.obtenerCliente).mockResolvedValue(ficha({ estado }));
    vi.mocked(api.cambiarEstadoCliente).mockResolvedValue(ficha({ estado: destino }));
    montar('/clientes/4');

    await userEvent.click(await screen.findByTestId('btn-cambiar-estado'));
    expect(screen.getByTestId('btn-cambiar-estado')).toHaveTextContent(accion);
    await userEvent.click(screen.getByTestId('btn-confirmar-estado'));

    expect(api.cambiarEstadoCliente).toHaveBeenCalledWith(4, destino);
    await waitFor(() => expect(screen.getByTestId('ficha-estado')).toHaveTextContent(destino));
    expect(screen.queryByTestId('modal-estado')).toBeNull();
  });

  it('CA-4 · el bloqueo por pólizas vigentes se muestra en el modal', async () => {
    vi.mocked(api.cambiarEstadoCliente).mockRejectedValue(
      new ApiError(409, { mensaje: 'No se puede inactivar el cliente: tiene 2 pólizas vigentes' }),
    );
    montar('/clientes/4');

    await userEvent.click(await screen.findByTestId('btn-cambiar-estado'));
    await userEvent.click(screen.getByTestId('btn-confirmar-estado'));

    expect(await screen.findByTestId('estado-error')).toHaveTextContent('2 pólizas vigentes');
    expect(screen.getByTestId('ficha-estado')).toHaveTextContent('Cliente');
  });

  it('HU-020 CA-4 · sin `clientes.editar` (Recepción, Cobros) no se edita ni se cambia el estado', async () => {
    const { unmount } = montar('/clientes/4', 'Recepción');
    await screen.findByTestId('ficha-nombre');
    expect(screen.queryByTestId('btn-editar-cliente')).toBeNull();
    expect(screen.queryByTestId('btn-cambiar-estado')).toBeNull();
    unmount();

    montar('/clientes/4', 'Cobros');
    await screen.findByTestId('ficha-nombre');
    expect(screen.queryByTestId('btn-editar-cliente')).toBeNull();
    expect(screen.queryByTestId('btn-cambiar-estado')).toBeNull();
  });
});
