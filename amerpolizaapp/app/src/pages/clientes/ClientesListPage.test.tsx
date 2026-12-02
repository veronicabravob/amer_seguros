/** HU-008 — listado de clientes conectado al API. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../../api/clientes';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import ClientesListPage from './ClientesListPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  listarClientes: vi.fn(),
  listarBorradores: vi.fn(),
}));

function fila(id: number, extra: Partial<api.ClienteFila> = {}): api.ClienteFila {
  return {
    id,
    tipo: 'Persona',
    nombre: `Persona ${id}`,
    tipo_documento: 'C.C.',
    documento: `79.512.${String(id).padStart(3, '0')}`,
    telefono: '+57 310 200 1102',
    correo: '',
    ciudad: 'Duitama',
    estado: 'Cliente',
    polizas: 0,
    creado_en: '2026-11-10T10:00:00-05:00',
    ...extra,
  };
}

function pagina(
  resultados: api.ClienteFila[],
  extra: Partial<api.PaginaClientes> = {},
): api.PaginaClientes {
  return {
    resultados,
    total: resultados.length,
    total_agencia: 12,
    pagina: 1,
    tam: 25,
    paginas: 1,
    conteos: { todos: 12, Cliente: 9, Prospecto: 2, Inactivo: 1 },
    ciudades: ['Duitama', 'Sogamoso', 'Tunja'],
    ...extra,
  };
}

function Detalle() {
  return <div>detalle {useParams().id}</div>;
}

// HU-049: el Técnico es el perfil que crea clientes sin ser Administrador.
function montar(rol = 'Técnico', ruta = '/clientes') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/clientes" element={<ClientesListPage />} />
          <Route path="/clientes/nuevo" element={<div>formulario</div>} />
          <Route path="/clientes/:id" element={<Detalle />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

const ultimaLlamada = () => vi.mocked(api.listarClientes).mock.calls.at(-1)?.[0];

beforeEach(() => {
  vi.mocked(api.listarBorradores).mockReset().mockResolvedValue([]);
  vi.mocked(api.listarClientes)
    .mockReset()
    .mockResolvedValue(
      pagina([
        fila(1, {
          tipo: 'Empresa',
          nombre: 'Andina Construcciones SAS',
          tipo_documento: 'NIT',
          polizas: 3,
        }),
        fila(2, { nombre: 'Alberto Guzmán Latorre' }),
        fila(3, { tipo: 'Consorcio', nombre: 'Consorcio Vial Boyacá', estado: 'Inactivo' }),
      ]),
    );
});

describe('ClientesListPage', () => {
  it('CA-1 · muestra las filas, el conteo "X de Y" y los contadores de los chips', async () => {
    montar();

    expect(await screen.findAllByTestId('cliente-fila')).toHaveLength(3);
    expect(screen.getByTestId('clientes-conteo')).toHaveTextContent('3 de 12 clientes');
    expect(screen.getByTestId('chip-prospecto')).toHaveTextContent('2');
    expect(screen.getByTestId('chip-inactivo')).toHaveTextContent('1');
    expect(screen.getAllByTestId('cliente-polizas')[0]).toHaveTextContent('3');
    expect(ultimaLlamada()).toMatchObject({ pagina: 1, estado: [] });
  });

  it('CA-7 · etiqueta de tipo, avatar con iniciales y fila inactiva atenuada', async () => {
    montar();
    const filas = await screen.findAllByTestId('cliente-fila');

    expect(within(filas[0]).getByTestId('cliente-tipo')).toHaveTextContent('EMPRESA');
    expect(within(filas[0]).getByTestId('cliente-avatar')).toHaveTextContent('AC');
    expect(within(filas[0]).getByTestId('cliente-avatar')).toHaveClass('emp');
    expect(within(filas[1]).getByTestId('cliente-tipo')).toHaveTextContent('PERSONA');
    expect(within(filas[1]).getByTestId('cliente-avatar')).toHaveTextContent('AG');
    expect(within(filas[2]).getByTestId('cliente-tipo')).toHaveTextContent('CONSORCIO');
    expect(within(filas[2]).getByTestId('cliente-avatar')).toHaveClass('con');
    expect(filas[2]).toHaveClass('off');
    expect(filas[1]).not.toHaveClass('off');
  });

  it('CA-2 · el chip Prospectos filtra por estado en el API', async () => {
    montar();
    await screen.findAllByTestId('cliente-fila');

    await userEvent.click(screen.getByTestId('chip-prospecto'));

    await waitFor(() =>
      expect(ultimaLlamada()).toMatchObject({ estado: ['Prospecto'], pagina: 1 }),
    );
  });

  it('el estado de la URL inicializa el chip', async () => {
    montar('Asesor comercial', '/clientes?estado=Prospecto');
    await screen.findAllByTestId('cliente-fila');

    expect(ultimaLlamada()).toMatchObject({ estado: ['Prospecto'] });
    expect(screen.getByTestId('chip-prospecto')).toHaveClass('on');
  });

  it('CA-3 y CA-4 · búsqueda, tipo, ciudad y estado se combinan en la consulta', async () => {
    montar();
    await screen.findAllByTestId('cliente-fila');

    await userEvent.type(screen.getByTestId('cliente-buscador'), 'gil');
    const u = userEvent.setup();
    await elegirEnFiltro(u, 'cliente-filtro-tipo', ['Persona']);
    await elegirEnFiltro(u, 'cliente-filtro-ciudad', ['Duitama']);
    await userEvent.click(screen.getByTestId('chip-cliente'));

    await waitFor(() =>
      expect(ultimaLlamada()).toEqual({
        q: 'gil',
        estado: ['Cliente'],
        tipo: { valores: ['Persona'], excluir: false },
        ciudad: { valores: ['Duitama'], excluir: false },
        pagina: 1,
      }),
    );
  });

  it('CA-5 · sin resultados ofrece "Limpiar filtros", que restablece todo', async () => {
    montar();
    await screen.findAllByTestId('cliente-fila');
    vi.mocked(api.listarClientes).mockResolvedValue(pagina([]));

    await userEvent.type(screen.getByTestId('cliente-buscador'), 'zzz');
    await userEvent.click(screen.getByTestId('chip-inactivo'));

    expect(await screen.findByTestId('clientes-vacio')).toHaveTextContent(
      'Ningún cliente cumple los criterios',
    );
    await userEvent.click(screen.getByTestId('btn-limpiar-filtros'));

    await waitFor(() =>
      expect(ultimaLlamada()).toEqual({
        q: '',
        estado: [],
        tipo: { valores: [], excluir: false },
        ciudad: { valores: [], excluir: false },
        pagina: 1,
      }),
    );
    expect(screen.getByTestId('cliente-buscador')).toHaveValue('');
  });

  it('sin clientes y sin filtros no ofrece limpiar', async () => {
    vi.mocked(api.listarClientes).mockResolvedValue(pagina([], { total_agencia: 0 }));
    montar();

    expect(await screen.findByTestId('clientes-vacio')).toHaveTextContent(
      'Aún no hay clientes registrados',
    );
    expect(screen.queryByTestId('btn-limpiar-filtros')).toBeNull();
  });

  it('RN-2 · la paginación pide la página siguiente al API', async () => {
    vi.mocked(api.listarClientes).mockResolvedValue(pagina([fila(1)], { total: 30, paginas: 2 }));
    montar();
    await screen.findAllByTestId('cliente-fila');

    await userEvent.click(screen.getByTestId('clientes-pagina-siguiente'));

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ pagina: 2 }));
  });

  it('CA-6 · el clic en la fila abre el detalle', async () => {
    montar();
    const filas = await screen.findAllByTestId('cliente-fila');

    await userEvent.click(within(filas[1]).getByTestId('cliente-nombre'));

    expect(screen.getByText('detalle 2')).toBeInTheDocument();
  });

  it('CA-6 · el botón de ver abre el detalle', async () => {
    montar();
    await screen.findAllByTestId('cliente-fila');

    await userEvent.click(screen.getByRole('button', { name: 'Ver Andina Construcciones SAS' }));

    expect(screen.getByText('detalle 1')).toBeInTheDocument();
  });

  it('HU-049 · el botón Crear cliente sólo aparece a quien tiene `clientes.crear` (no el asesor)', async () => {
    montar('Asesor comercial');
    await screen.findAllByTestId('cliente-fila');

    expect(screen.queryByTestId('btn-crear-cliente')).toBeNull();
  });

  it('Crear cliente abre el selector de tipo y lleva al formulario', async () => {
    montar();
    await screen.findAllByTestId('cliente-fila');

    await userEvent.click(screen.getByTestId('btn-crear-cliente'));
    await userEvent.click(screen.getByTestId('tipo-cliente-empresa'));

    expect(screen.getByText('formulario')).toBeInTheDocument();
  });

  it('HU-009 CA-6 · los borradores pendientes se retoman desde el listado', async () => {
    vi.mocked(api.listarBorradores).mockResolvedValue([
      { id: 9, tipo: 'Persona', nombre: 'Marina A medias', documento: '', actualizado_en: '' },
    ]);
    montar();
    await screen.findAllByTestId('cliente-fila');

    await userEvent.click(await screen.findByTestId('btn-borradores'));
    expect(screen.getByTestId('btn-borradores')).toHaveTextContent('Borradores (1)');
    await userEvent.click(screen.getByTestId('borrador-fila'));

    expect(screen.getByText('formulario')).toBeInTheDocument();
  });

  it('HU-049 · Cobros crea clientes y retoma borradores', async () => {
    vi.mocked(api.listarBorradores).mockResolvedValue([
      { id: 9, tipo: 'Persona', nombre: 'Marina A medias', documento: '', actualizado_en: '' },
    ]);
    montar('Cobros');
    await screen.findAllByTestId('cliente-fila');

    expect(screen.getByTestId('btn-crear-cliente')).toBeInTheDocument();
    expect(await screen.findByTestId('btn-borradores')).toHaveTextContent('Borradores (1)');
  });

  it('sin borradores no aparece el botón; el asesor ni los consulta', async () => {
    montar('Asesor comercial');
    await screen.findAllByTestId('cliente-fila');

    expect(screen.queryByTestId('btn-borradores')).toBeNull();
    expect(api.listarBorradores).not.toHaveBeenCalled();
  });

  it('un error del API ofrece reintentar', async () => {
    vi.mocked(api.listarClientes)
      .mockRejectedValueOnce(new Error('Servicio caído'))
      .mockResolvedValue(pagina([fila(1)]));
    montar();

    expect(await screen.findByTestId('clientes-error')).toHaveTextContent('Servicio caído');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

    expect(await screen.findAllByTestId('cliente-fila')).toHaveLength(1);
  });
});

describe('HU-024 · selección en clientes', () => {
  it('CA-1 y CA-3 · conteo en la barra y en el encabezado; "Limpiar" la vacía', async () => {
    const u = userEvent.setup();
    montar('Administrador');
    const casillas = await screen.findAllByTestId('cliente-casilla');
    await u.click(casillas[0]);
    await u.click(casillas[1]);
    expect(screen.getByTestId('bulk-conteo')).toHaveTextContent('2 seleccionados');
    expect(screen.getByTestId('clientes-conteo')).toHaveTextContent('2 seleccionados');
    await u.click(screen.getByTestId('bulk-limpiar'));
    expect(screen.queryByTestId('bulkbar')).toBeNull();
    expect(screen.getByTestId('clientes-conteo')).toHaveTextContent('0 seleccionados');
  });

  it('CA-6 · la casilla no abre el detalle', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('cliente-casilla');
    await u.click(casillas[0]);
    expect(screen.queryByText(/^detalle/)).toBeNull();
    expect(casillas[0]).toBeChecked();
  });

  it('CA-2 · el encabezado marca todos los de la página', async () => {
    const u = userEvent.setup();
    montar();
    const filas = await screen.findAllByTestId('cliente-fila');
    await u.click(screen.getByTestId('sel-todas'));
    expect(screen.getByTestId('bulk-conteo')).toHaveTextContent(
      `${filas.length} seleccionados · todos los de esta página`,
    );
  });

  it('RN-1 · buscar con selección avisa antes de aplicar el filtro', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('cliente-casilla');
    await u.click(casillas[0]);
    const llamadas = vi.mocked(api.listarClientes).mock.calls.length;

    await u.type(screen.getByTestId('cliente-buscador'), 'a');
    expect(screen.getByTestId('aviso-seleccion')).toHaveTextContent('1 cliente');
    expect(vi.mocked(api.listarClientes).mock.calls.length).toBe(llamadas);
    await u.click(screen.getByTestId('btn-conservar-seleccion'));
    expect(screen.getByTestId('cliente-buscador')).toHaveValue('');
    expect(casillas[0]).toBeChecked();

    await elegirEnFiltro(u, 'cliente-filtro-tipo', ['Empresa']);
    await u.click(screen.getByTestId('btn-seguir-sin-seleccion'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ tipo: { valores: ['Empresa'] }, pagina: 1 }));
    expect(screen.queryByTestId('bulkbar')).toBeNull();
  });

  it('RN-1 · cambiar de página con selección también avisa', async () => {
    const u = userEvent.setup();
    vi.mocked(api.listarClientes).mockResolvedValue(pagina([fila(1), fila(2)], { total: 60, paginas: 3 }));
    montar();
    const casillas = await screen.findAllByTestId('cliente-casilla');
    await u.click(casillas[0]);
    await u.click(screen.getByTestId('clientes-pagina-siguiente'));
    await u.click(screen.getByTestId('btn-seguir-sin-seleccion'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ pagina: 2 }));
  });

  it('los botones sin comportamiento del prototipo ya no aparecen', async () => {
    const u = userEvent.setup();
    montar('Administrador');
    const casillas = await screen.findAllByTestId('cliente-casilla');
    await u.click(casillas[0]);
    expect(screen.queryByText('Segmentar')).toBeNull();
    expect(screen.queryByText('Enviar email')).toBeNull();
  });
});

describe('HU-025 · exportar desde el listado de clientes', () => {
  it('CA-1 y CA-2 · lo filtrado desde la barra de herramientas y lo seleccionado desde la barra de acciones', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('cliente-casilla');
    await u.click(screen.getByTestId('btn-exportar'));
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('del filtro actual');
    await u.click(screen.getByTestId('btn-cancelar-exportar'));

    await u.click(casillas[0]);
    await u.click(casillas[1]);
    await u.click(screen.getByTestId('bulk-accion-exportar'));
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('Se exportarán los 2 clientes seleccionados');
  });
});

describe('HU-047 · filtros múltiples de clientes', () => {
  it('varios estados, tipos excluidos y ciudades, en la URL y con «Limpiar filtros»', async () => {
    const u = userEvent.setup();
    montar('Asesor comercial', '/clientes?estado=Cliente&estado=Prospecto&ciudad=Duitama');
    await screen.findAllByTestId('cliente-fila');
    expect(ultimaLlamada()).toMatchObject({
      estado: ['Cliente', 'Prospecto'],
      ciudad: { valores: ['Duitama'], excluir: false },
    });
    expect(screen.getByTestId('chip-cliente')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('chip-prospecto')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('cliente-filtro-ciudad')).toHaveTextContent('Duitama');

    await elegirEnFiltro(u, 'cliente-filtro-tipo', ['Consorcio'], { excluir: true });
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ tipo: { valores: ['Consorcio'], excluir: true } }));
    expect(screen.getByTestId('cliente-filtro-tipo')).toHaveTextContent('Todos menos Consorcio');
    expect(screen.getByTestId('filtros-activos')).toHaveTextContent('3 filtros activos');

    await u.click(screen.getByTestId('filtros-limpiar'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ estado: [], tipo: { valores: [] }, ciudad: { valores: [] } }));
    expect(screen.queryByTestId('filtros-limpiar')).not.toBeInTheDocument();
  });
});
