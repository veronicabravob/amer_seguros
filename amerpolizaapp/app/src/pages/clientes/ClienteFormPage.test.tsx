/** HU-009 — formulario de alta de cliente conectado al API. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/clientes';
import ClienteFormPage from './ClienteFormPage';

vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  crearCliente: vi.fn(),
  validarDocumento: vi.fn(),
  posiblesDuplicados: vi.fn(),
  obtenerBorrador: vi.fn(),
  actualizarBorrador: vi.fn(),
}));

function Ruta() {
  const { pathname, search } = useLocation();
  return <span data-testid="ruta">{pathname + search}</span>;
}

function montar(ruta = '/clientes/nuevo?tipo=Persona') {
  return render(
    <MemoryRouter initialEntries={[ruta]}>
      <Ruta />
      <Routes>
        <Route path="/clientes/nuevo" element={<ClienteFormPage />} />
        <Route path="/clientes" element={<div>listado</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function llenarPersona() {
  await userEvent.type(screen.getByTestId('campo-nombres'), 'Marina');
  await userEvent.type(screen.getByTestId('campo-apellidos'), 'Ficticia');
  await userEvent.type(screen.getByTestId('campo-documento'), '1052333444');
  await userEvent.type(screen.getByTestId('campo-telefono'), '+57 311 000 0001');
}

beforeEach(() => {
  vi.mocked(api.crearCliente).mockReset().mockResolvedValue({ id: 1 } as api.ClienteApi);
  vi.mocked(api.validarDocumento)
    .mockReset()
    .mockResolvedValue({ disponible: true, documento: '1.052.333.444', mensaje: '' });
  vi.mocked(api.obtenerBorrador).mockReset();
  vi.mocked(api.posiblesDuplicados).mockReset().mockResolvedValue([]);
  vi.mocked(api.actualizarBorrador).mockReset().mockResolvedValue({ id: 9 } as api.ClienteApi);
});

describe('ClienteFormPage', () => {
  it('CA-1 · empresa abre con NIT y sin campos de persona natural', () => {
    montar('/clientes/nuevo?tipo=Empresa');

    expect(screen.getByTestId('campo-tipo_documento')).toHaveValue('NIT');
    expect(screen.getByTestId('campo-tipo_documento')).toBeDisabled();
    expect(screen.getByTestId('campo-razon_social')).toBeInTheDocument();
    for (const campo of ['nombres', 'apellidos', 'genero', 'fecha_nacimiento', 'estado_civil', 'tiene_hijos']) {
      expect(screen.queryByTestId(`campo-${campo}`)).toBeNull();
    }
  });

  it('persona ofrece cédula, C.E., NIT y pasaporte', () => {
    montar();

    const opciones = screen.getAllByRole('option', { name: /cédula|NIT|Pasaporte/i });
    expect(opciones.map((o) => (o as HTMLOptionElement).value)).toEqual(['C.C.', 'C.E.', 'NIT', 'Pasaporte']);
  });

  it('CA-2 · crea la persona y vuelve al filtro Prospectos', async () => {
    montar();
    await llenarPersona();
    await userEvent.click(screen.getByTestId('campo-autoriza_datos'));

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    await waitFor(() => expect(screen.getByTestId('ruta')).toHaveTextContent('/clientes?estado=Prospecto'));
    const [tipo, valores, borrador] = vi.mocked(api.crearCliente).mock.calls[0];
    expect(tipo).toBe('Persona');
    expect(borrador).toBe(false);
    expect(valores).toMatchObject({ nombres: 'Marina', autoriza_datos: true });
  });

  it('CA-3 · sin documento no envía y señala el campo', async () => {
    montar();
    await userEvent.type(screen.getByTestId('campo-nombres'), 'Marina');

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    expect(screen.getByTestId('error-documento')).toHaveTextContent('Este campo es obligatorio');
    expect(screen.getByTestId('campo-documento')).toHaveAttribute('aria-invalid', 'true');
    expect(api.crearCliente).not.toHaveBeenCalled();
  });

  it('CA-3 · el documento repetido se avisa al salir del campo', async () => {
    vi.mocked(api.validarDocumento).mockResolvedValue({
      disponible: false,
      documento: '79.512.334',
      mensaje: 'Ya existe un cliente con este documento',
    });
    montar();

    await userEvent.type(screen.getByTestId('campo-documento'), '79512334');
    await userEvent.tab();

    expect(await screen.findByTestId('error-documento')).toHaveTextContent('Ya existe un cliente');
    expect(api.validarDocumento).toHaveBeenCalledWith('C.C.', '79512334', undefined);
  });

  it('el documento disponible se muestra normalizado', async () => {
    montar();

    await userEvent.type(screen.getByTestId('campo-documento'), '1052333444');
    await userEvent.tab();

    await waitFor(() => expect(screen.getByTestId('campo-documento')).toHaveValue('1.052.333.444'));
  });

  it('CA-3 · el 409 del API se muestra en el campo de documento', async () => {
    vi.mocked(api.crearCliente).mockRejectedValue(
      new ApiError(409, {
        codigo: 'documento_duplicado',
        mensaje: 'Ya existe un cliente con este documento',
        campo: 'documento',
      }),
    );
    montar();
    await llenarPersona();

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    expect(await screen.findByTestId('error-documento')).toHaveTextContent('Ya existe un cliente');
    expect(screen.getByTestId('ruta')).toHaveTextContent('/clientes/nuevo');
  });

  it('un error sin campo se muestra arriba', async () => {
    vi.mocked(api.crearCliente).mockRejectedValue(new ApiError(503, { mensaje: 'Servicio caído' }));
    montar();
    await llenarPersona();

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    expect(await screen.findByTestId('cliente-form-error')).toHaveTextContent('Servicio caído');
  });

  it('CA-4 · correo inválido marca el campo y no envía', async () => {
    montar();
    await llenarPersona();
    await userEvent.type(screen.getByTestId('campo-correo'), 'sin-arroba');

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    expect(screen.getByTestId('error-correo')).toBeInTheDocument();
    expect(api.crearCliente).not.toHaveBeenCalled();
  });

  it('CA-5 · el aviso de autorización cambia con el interruptor', async () => {
    montar();
    expect(screen.getByTestId('autoriza-datos-info')).toHaveTextContent('Sin autorización');

    await userEvent.click(screen.getByRole('switch', { name: 'Autoriza tratamiento de datos' }));

    expect(screen.getByTestId('autoriza-datos-info')).toHaveTextContent('fecha y el usuario');
  });

  it('CA-6 · guarda borrador sin mínimos y vuelve al listado', async () => {
    montar();
    await userEvent.type(screen.getByTestId('campo-nombres'), 'A medias');

    await userEvent.click(screen.getByTestId('btn-guardar-borrador'));

    await waitFor(() => expect(screen.getByTestId('ruta')).toHaveTextContent(/^\/clientes$/));
    expect(vi.mocked(api.crearCliente).mock.calls[0][2]).toBe(true);
  });

  it('CA-6 · retoma un borrador y lo completa', async () => {
    vi.mocked(api.obtenerBorrador).mockResolvedValue({
      ...api.clienteVacio('Persona'),
      id: 9,
      tipo: 'Persona',
      nombre: 'Marina',
      nombres: 'Marina',
      fecha_nacimiento: null,
      ingreso_mensual: null,
      patrimonio: null,
      autoriza_datos_en: null,
      autoriza_datos_por: null,
      estado: 'Prospecto',
      es_borrador: true,
      creado_en: '',
      actualizado_en: '',
    });
    montar('/clientes/nuevo?borrador=9');

    expect(await screen.findByTestId('campo-nombres')).toHaveValue('Marina');
    expect(screen.getByText('Retomar borrador')).toBeInTheDocument();
    await userEvent.type(screen.getByTestId('campo-apellidos'), 'Ficticia');
    await userEvent.type(screen.getByTestId('campo-documento'), '1052333444');
    await userEvent.type(screen.getByTestId('campo-telefono'), '311');
    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    await waitFor(() => expect(api.actualizarBorrador).toHaveBeenCalled());
    expect(vi.mocked(api.actualizarBorrador).mock.calls[0][0]).toBe(9);
    expect(vi.mocked(api.actualizarBorrador).mock.calls[0][2]).toBe(false);
  });

  it('un borrador inexistente muestra el error', async () => {
    vi.mocked(api.obtenerBorrador).mockRejectedValue(
      new ApiError(404, { mensaje: 'El recurso solicitado no existe' }),
    );
    montar('/clientes/nuevo?borrador=77');

    expect(await screen.findByTestId('cliente-form-error')).toHaveTextContent('no existe');
  });

  it('CA-7 · cancelar con cambios pide confirmación y permite seguir editando', async () => {
    montar();
    await userEvent.type(screen.getByTestId('campo-nombres'), 'Marina');

    await userEvent.click(screen.getByTestId('btn-cancelar-cliente'));

    expect(screen.getByTestId('modal-descartar')).toBeInTheDocument();
    await userEvent.click(screen.getByTestId('btn-seguir-editando'));
    expect(screen.queryByTestId('modal-descartar')).toBeNull();
    expect(screen.getByTestId('campo-nombres')).toHaveValue('Marina');

    await userEvent.click(screen.getByTestId('btn-cancelar-cliente'));
    await userEvent.click(screen.getByTestId('btn-descartar-cambios'));
    expect(screen.getByText('listado')).toBeInTheDocument();
  });

  it('CA-7 · cancelar sin cambios vuelve sin preguntar', async () => {
    montar();

    await userEvent.click(screen.getByTestId('btn-cancelar-cliente'));

    expect(screen.getByText('listado')).toBeInTheDocument();
  });

  it('HU-040 · avisa de un posible duplicado con su enlace y aun así permite crear', async () => {
    vi.mocked(api.posiblesDuplicados).mockResolvedValue([
      {
        id: 42,
        nombre: 'MARINA FICTICIA',
        tipo: 'Persona',
        tipo_documento: 'C.C.',
        documento: '',
        telefono: '3110000001',
        correo: '',
        estado: 'Cliente',
        motivos: ['Mismo nombre', 'Mismo teléfono'],
      },
    ]);
    montar();
    await llenarPersona();
    await userEvent.click(screen.getByTestId('campo-correo'));

    const aviso = await screen.findByTestId('cliente-posibles-duplicados');
    expect(aviso).toHaveTextContent('podría estar ya registrado');
    expect(aviso).toHaveTextContent('Mismo nombre, Mismo teléfono');
    expect(aviso).toHaveTextContent('sin documento');
    expect(screen.getByTestId('cliente-duplicado-link')).toHaveAttribute('href', '/clientes/42');
    const [valores, excluir] = vi.mocked(api.posiblesDuplicados).mock.calls.at(-1)!;
    expect(valores.nombres).toBe('Marina');
    expect(excluir).toBeUndefined();

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));
    await waitFor(() => expect(api.crearCliente).toHaveBeenCalled());
  });

  it('HU-040 · con sólo un nombre no consulta duplicados y un fallo de red no muestra nada', async () => {
    montar();
    await userEvent.type(screen.getByTestId('campo-nombres'), 'Marina');
    await userEvent.click(screen.getByTestId('campo-apellidos'));
    expect(api.posiblesDuplicados).not.toHaveBeenCalled();

    vi.mocked(api.posiblesDuplicados).mockRejectedValue(new Error('sin red'));
    await userEvent.type(screen.getByTestId('campo-apellidos'), 'Ficticia');
    await userEvent.click(screen.getByTestId('campo-ciudad'));
    await waitFor(() => expect(api.posiblesDuplicados).toHaveBeenCalled());
    expect(screen.queryByTestId('cliente-posibles-duplicados')).toBeNull();
  });

  it('HU-040 · borrar los datos quita el aviso', async () => {
    vi.mocked(api.posiblesDuplicados).mockResolvedValue([
      {
        id: 7, nombre: 'MARINA FICTICIA', tipo: 'Persona', tipo_documento: 'C.E.', documento: '1052333444',
        telefono: '', correo: '', estado: 'Prospecto', motivos: ['Mismo número de documento con otro tipo (C.E.)'],
      },
    ]);
    montar();
    await userEvent.type(screen.getByTestId('campo-documento'), '1052333444');
    await userEvent.click(screen.getByTestId('campo-ciudad'));
    expect(await screen.findByTestId('cliente-posibles-duplicados')).toHaveTextContent('otro tipo');

    await userEvent.clear(screen.getByTestId('campo-documento'));
    await userEvent.click(screen.getByTestId('campo-ciudad'));
    await waitFor(() => expect(screen.queryByTestId('cliente-posibles-duplicados')).toBeNull());
  });
});
