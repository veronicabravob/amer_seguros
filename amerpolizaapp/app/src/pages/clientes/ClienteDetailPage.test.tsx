/** HU-010 — ficha del cliente conectada al API. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/clientes';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import ClienteDetailPage from './ClienteDetailPage';

vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  obtenerCliente: vi.fn(),
  polizasDelCliente: vi.fn(),
  actividadDelCliente: vi.fn(),
  cambiarPreferencias: vi.fn(),
}));

function ficha(extra: Partial<api.ClienteFicha> = {}): api.ClienteFicha {
  return {
    ...api.clienteVacio('Persona'),
    id: 4,
    tipo: 'Persona',
    nombre: 'Alberto Guzmán Latorre',
    nombres: 'Alberto',
    apellidos: 'Guzmán Latorre',
    documento: '79.512.334',
    telefono: '+57 310 200 1102',
    correo: 'alberto@correo.co',
    ciudad: 'Tunja',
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

function Poliza() {
  return <div>póliza {useParams().id}</div>;
}

function montar(rol = 'Técnico', ruta = '/clientes/4') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/clientes/:id" element={<ClienteDetailPage />} />
          <Route path="/clientes" element={<div>listado</div>} />
          <Route path="/polizas/:id" element={<Poliza />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerCliente).mockReset().mockResolvedValue(ficha());
  vi.mocked(api.polizasDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(api.actividadDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(api.cambiarPreferencias).mockReset();
});

describe('ClienteDetailPage', () => {
  it('CA-1 · muestra nombre, tipo, documento, contacto, ciudad y estado', async () => {
    montar();

    expect(await screen.findByTestId('ficha-nombre')).toHaveTextContent('Alberto Guzmán Latorre');
    expect(screen.getByTestId('ficha-tipo')).toHaveTextContent('PERSONA');
    expect(screen.getByTestId('ficha-documento')).toHaveTextContent('C.C. 79.512.334');
    expect(screen.getByTestId('ficha-telefono')).toHaveTextContent('+57 310 200 1102');
    expect(screen.getByTestId('ficha-correo')).toHaveTextContent('alberto@correo.co');
    expect(screen.getByTestId('ficha-ciudad')).toHaveTextContent('Tunja');
    expect(screen.getByTestId('ficha-estado')).toHaveTextContent('Cliente');
    expect(api.obtenerCliente).toHaveBeenCalledWith(4, expect.anything());
  });

  it('CA-3 · sin pólizas muestra el vacío con "Crear póliza"', async () => {
    montar();

    expect(await screen.findByTestId('polizas-vacio')).toHaveTextContent('Este cliente aún no tiene pólizas');
    expect(screen.getByTestId('btn-crear-poliza')).toHaveAttribute('href', '/polizas/nueva?cliente=4');
  });

  it('CA-3 · quien no puede crear (el asesor, HU-049) no ve la acción', async () => {
    montar('Asesor comercial');

    await screen.findByTestId('polizas-vacio');
    expect(screen.queryByTestId('btn-crear-poliza')).toBeNull();
    expect(screen.queryByTestId('btn-nueva-poliza')).toBeNull();
  });

  it('CA-2 · lista las pólizas y cada una abre su detalle', async () => {
    vi.mocked(api.polizasDelCliente).mockResolvedValue([
      { id: 31, numero: 'POL-031', ramo: 'Autos', aseguradora: 'Ficticia', prima: '1200000.00', estado: 'Vigente' },
    ]);
    montar();

    const fila = await screen.findByTestId('poliza-fila');
    expect(within(fila).getByText('POL-031')).toBeInTheDocument();
    expect(within(fila).getByText('Autos')).toBeInTheDocument();
    expect(within(fila).getByText('Ficticia')).toBeInTheDocument();
    expect(fila).toHaveTextContent('$ 1.200.000');
    expect(fila).toHaveTextContent('Vigente');

    await userEvent.click(fila);
    expect(screen.getByText('póliza 31')).toBeInTheDocument();
  });

  it('CA-4 · cambiar un interruptor lo guarda en el API', async () => {
    vi.mocked(api.cambiarPreferencias).mockResolvedValue(ficha({ notif_cumpleanos: true }));
    montar();

    const interruptor = await screen.findByTestId('notif-notif_cumpleanos');
    expect(interruptor).toHaveAttribute('aria-checked', 'false');
    await userEvent.click(interruptor);

    expect(api.cambiarPreferencias).toHaveBeenCalledWith(4, { notif_cumpleanos: true });
    await waitFor(() => expect(interruptor).toHaveAttribute('aria-checked', 'true'));
    expect(api.actividadDelCliente).toHaveBeenCalledTimes(2);
  });

  it('HU-049 · el asesor ve las preferencias pero no puede cambiarlas', async () => {
    montar('Asesor comercial');

    const interruptor = await screen.findByTestId('notif-notif_cumpleanos');
    expect(interruptor).toHaveAttribute('aria-disabled', 'true');
    await userEvent.click(interruptor);

    expect(api.cambiarPreferencias).not.toHaveBeenCalled();
    expect(interruptor).toHaveAttribute('aria-checked', 'false');
    expect(screen.queryByTestId('btn-editar-cliente')).toBeNull();
  });

  it('CA-4 · si el API falla el interruptor vuelve y se avisa', async () => {
    vi.mocked(api.cambiarPreferencias).mockRejectedValue(new ApiError(503, { mensaje: 'Servicio caído' }));
    montar();

    const interruptor = await screen.findByTestId('notif-notif_cumpleanos');
    await userEvent.click(interruptor);

    expect(await screen.findByRole('alert')).toHaveTextContent('Servicio caído');
    expect(interruptor).toHaveAttribute('aria-checked', 'false');
  });

  it('avisa que sin autorización no se envían correos', async () => {
    montar();

    expect(await screen.findByTestId('notif-sin-autorizacion')).toBeInTheDocument();
  });

  it('RN-2 · muestra la actividad con usuario y cambios', async () => {
    vi.mocked(api.actividadDelCliente).mockResolvedValue([
      {
        id: 2,
        accion: 'editar',
        resumen: 'Cambió las preferencias de notificación',
        usuario: 'Carlos Rincón',
        fecha: new Date().toISOString(),
        cambios: [{ campo: 'notif_cumpleanos', antes: false, despues: true }],
      },
      {
        id: 1,
        accion: 'crear',
        resumen: 'Creó el cliente Alberto Guzmán Latorre',
        usuario: null,
        fecha: '2026-01-02T10:00:00-05:00',
        cambios: [],
      },
    ]);
    montar();

    const items = await screen.findAllByTestId('actividad-item');
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent('Tarjeta de cumpleaños: No → Sí');
    expect(items[0]).toHaveTextContent('Carlos Rincón');
    expect(items[1]).toHaveTextContent('Creó el cliente');
  });

  it('CA-5 · un id inexistente muestra "Cliente no encontrado" con enlace al listado', async () => {
    vi.mocked(api.obtenerCliente).mockRejectedValue(new ApiError(404, { codigo: 'no_encontrado' }));
    montar('Asesor comercial', '/clientes/999');

    expect(await screen.findByTestId('cliente-no-encontrado')).toHaveTextContent('Cliente no encontrado');
    await userEvent.click(screen.getByTestId('link-volver-clientes'));
    expect(screen.getByText('listado')).toBeInTheDocument();
  });

  it('CA-5 · un id que no es número también es "no encontrado"', () => {
    montar('Asesor comercial', '/clientes/abc');

    expect(screen.getByTestId('cliente-no-encontrado')).toBeInTheDocument();
    expect(api.obtenerCliente).not.toHaveBeenCalled();
  });

  it('otro error ofrece reintentar', async () => {
    vi.mocked(api.obtenerCliente)
      .mockRejectedValueOnce(new ApiError(503, { mensaje: 'Servicio caído' }))
      .mockResolvedValue(ficha());
    montar();

    expect(await screen.findByTestId('cliente-error')).toHaveTextContent('Servicio caído');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByTestId('ficha-nombre')).toBeInTheDocument();
  });
});

describe('utilidades de la ficha', () => {
  it('haceCuanto', () => {
    const ahora = new Date('2026-11-27T12:00:00Z');
    expect(api.haceCuanto('2026-11-27T11:59:40Z', ahora)).toBe('hace un momento');
    expect(api.haceCuanto('2026-11-27T11:55:00Z', ahora)).toBe('hace 5 min');
    expect(api.haceCuanto('2026-11-27T09:00:00Z', ahora)).toBe('hace 3 h');
    expect(api.haceCuanto('2026-11-26T11:00:00Z', ahora)).toBe('hace 1 día');
    expect(api.haceCuanto('2026-11-20T12:00:00Z', ahora)).toBe('hace 7 días');
    expect(api.haceCuanto('2026-01-02T12:00:00Z', ahora)).toBe('02 Ene 2026');
  });

  it('textoDeValor', () => {
    expect(api.textoDeValor(true)).toBe('Sí');
    expect(api.textoDeValor(false)).toBe('No');
    expect(api.textoDeValor('')).toBe('—');
    expect(api.textoDeValor(null)).toBe('—');
    expect(api.textoDeValor('311')).toBe('311');
  });
});
