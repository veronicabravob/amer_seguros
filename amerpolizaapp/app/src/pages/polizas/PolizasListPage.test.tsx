/** HU-012 — listado de pólizas conectado al API. */

import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState, type ReactNode } from 'react';
import { MemoryRouter, Route, Routes, useLocation, useParams } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../../api/polizas';
import { SearchContext } from '../../context/useGlobalSearch';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import PolizasListPage from './PolizasListPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/polizas', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/polizas')>()),
  listarPolizas: vi.fn(),
}));

function filaPoliza(id: number, extra: Partial<api.PolizaFila> = {}): api.PolizaFila {
  return {
    id,
    numero: `POL-${id}`,
    tipo: 'Individual',
    riesgo: 'Placa KLM-482',
    cliente_id: 10 + id,
    cliente: `Cliente ${id} SAS`,
    documento: '900.611.470-2',
    aseguradora_id: 1,
    aseguradora: 'Allianz Seguros',
    ramo_id: 2,
    ramo: 'Autos/Vehículos · Livianos',
    prima_total: '14880000.00',
    fecha_inicio: '2025-02-01',
    fecha_fin: '2027-02-01',
    estado: 'Vigente',
    estado_vigencia: 'Vigente',
    dias_restantes: 245,
    avance: 52,
    etiqueta_dias: '245 días restantes',
    nueva: false,
    renovacion: false,
    asesor: 'Laura Gómez',
    documentos_pendientes: [],
    ...extra,
  };
}

function pagina(resultados: api.PolizaFila[], extra: Partial<api.PaginaPolizas> = {}): api.PaginaPolizas {
  return {
    resultados,
    total: resultados.length,
    total_agencia: 12,
    pagina: 1,
    tam: 25,
    paginas: 1,
    conteos: { todas: 12, vigente: 7, por_vencer: 3, vencida: 2, no_renovable: 4, nueva: 3, cancelada: 1 },
    aseguradoras: [
      { id: 1, nombre: 'Allianz Seguros' },
      { id: 3, nombre: 'Berkley International Seguros' },
    ],
    ramos: [
      { id: 2, nombre: 'Autos/Vehículos · Livianos' },
      { id: 4, nombre: 'Cumplimiento' },
    ],
    ...extra,
  };
}

function Detalle() {
  const { state } = useLocation();
  return (
    <div>
      detalle {useParams().id} desde {(state as { desde?: string } | null)?.desde}
    </div>
  );
}

function UbicacionActual() {
  const { pathname, search } = useLocation();
  return <div data-testid="ubicacion">{pathname + search}</div>;
}

let fijarBusqueda: (valor: string) => void = () => {};

function ConBusqueda({ children }: { children: ReactNode }) {
  const [search, setSearch] = useState('');
  fijarBusqueda = setSearch;
  return <SearchContext.Provider value={{ search, setSearch }}>{children}</SearchContext.Provider>;
}

function montar(rol = 'Asesor comercial', ruta = '/polizas') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <ConBusqueda>
        <MemoryRouter initialEntries={[ruta]}>
          <Routes>
            <Route
              path="/polizas"
              element={
                <>
                  <PolizasListPage />
                  <UbicacionActual />
                </>
              }
            />
            <Route path="/polizas/:id" element={<Detalle />} />
          </Routes>
        </MemoryRouter>
      </ConBusqueda>
    </ConSesion>,
  );
}

const ultimaLlamada = () => vi.mocked(api.listarPolizas).mock.calls.at(-1)?.[0];

beforeEach(() => {
  vi.mocked(api.listarPolizas)
    .mockReset()
    .mockResolvedValue(
      pagina([
        filaPoliza(1, { numero: '994-0024-14', nueva: true }),
        filaPoliza(2, {
          numero: '100-0575-31',
          estado_vigencia: 'Por vencer',
          dias_restantes: 12,
          avance: 96,
          etiqueta_dias: 'Vence en 12 días',
          renovacion: true,
        }),
        filaPoliza(3, {
          numero: 'AUT-4451-08',
          estado_vigencia: 'Vencida',
          dias_restantes: -26,
          avance: 100,
          etiqueta_dias: 'Vencida hace 26 días',
        }),
      ]),
    );
});

describe('HU-012 · listado de pólizas', () => {
  it('CA-1 · cada fila muestra estado, barra de avance y días', async () => {
    montar();
    const filas = await screen.findAllByTestId('poliza-fila');
    expect(filas).toHaveLength(3);
    expect(within(filas[1]).getByTestId('poliza-estado')).toHaveTextContent('Por vencer');
    expect(within(filas[1]).getByTestId('poliza-estado')).toHaveClass('st-vencer');
    expect(within(filas[1]).getByTestId('poliza-dias')).toHaveTextContent('Vence en 12 días');
    expect(within(filas[1]).getByTestId('poliza-avance')).toHaveAttribute('aria-valuenow', '96');
    expect(within(filas[2]).getByTestId('poliza-estado')).toHaveClass('st-vencida');
    expect(within(filas[0]).getByText('$ 14.880.000')).toBeInTheDocument();
    expect(within(filas[0]).getByText('01 Feb 2025 → 01 Feb 2027')).toBeInTheDocument();
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('3 de 12 pólizas');
  });

  it('CA-2 · el chip "Por vencer" filtra en el API y queda en la URL', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('poliza-fila');
    expect(screen.getByTestId('chip-por_vencer')).toHaveTextContent('Por vencer3');

    await usuario.click(screen.getByTestId('chip-por_vencer'));

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ estado: ['por_vencer'], pagina: 1 }));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/polizas?estado=por_vencer');
    expect(screen.getByTestId('chip-por_vencer')).toHaveClass('on');
  });

  it('HU-045 · el chip "Canceladas" muestra su contador y filtra en el API', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('poliza-fila');
    expect(screen.getByTestId('chip-cancelada')).toHaveTextContent('Canceladas1');
    expect(screen.getByTestId('chip-no_renovable')).toHaveTextContent('No renovables4');

    await usuario.click(screen.getByTestId('chip-cancelada'));

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ estado: ['cancelada'], pagina: 1 }));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/polizas?estado=cancelada');
    expect(api.leerListado(new URLSearchParams('estado=cancelada')).estado).toEqual(['cancelada']);
    // HU-047: con selección múltiple se combina con otros chips.
    await usuario.click(screen.getByTestId('chip-vencida'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ estado: ['cancelada', 'vencida'] }));
    expect(screen.getByTestId('chip-cancelada')).toHaveAttribute('aria-pressed', 'true');
  });

  it('CA-3 · aseguradora y ramo se combinan con el chip activo', async () => {
    const usuario = userEvent.setup();
    montar('Asesor comercial', '/polizas?estado=vigente');
    await screen.findAllByTestId('poliza-fila');

    await elegirEnFiltro(usuario, 'poliza-filtro-aseguradora', ['Berkley']);
    await elegirEnFiltro(usuario, 'poliza-filtro-ramo', ['Cumplimiento']);

    await waitFor(() =>
      expect(ultimaLlamada()).toMatchObject({
        estado: ['vigente'],
        aseguradora: { valores: [3], excluir: false },
        ramo: { valores: [4], excluir: false },
      }),
    );
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('estado=vigente&aseguradora=3&ramo=4');
  });

  it('CA-4 · la vista de tarjetas conserva filtros y búsqueda', async () => {
    const usuario = userEvent.setup();
    montar('Asesor comercial', '/polizas?estado=vencida');
    await screen.findAllByTestId('poliza-fila');
    act(() => fijarBusqueda('andina'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ q: 'andina' }));
    const llamadas = vi.mocked(api.listarPolizas).mock.calls.length;

    await usuario.click(screen.getByTestId('vista-tarjetas'));

    const tarjetas = await screen.findAllByTestId('poliza-tarjeta');
    expect(tarjetas).toHaveLength(3);
    expect(within(tarjetas[0]).getByTestId('poliza-numero')).toHaveTextContent('994-0024-14');
    expect(within(tarjetas[0]).getByTestId('poliza-cliente')).toHaveTextContent('Cliente 1 SAS');
    expect(within(tarjetas[0]).getByTestId('poliza-aseguradora')).toHaveTextContent('Allianz Seguros');
    expect(within(tarjetas[0]).getByTestId('poliza-ramo')).toHaveTextContent('Autos/Vehículos · Livianos');
    expect(within(tarjetas[0]).getByTestId('poliza-prima')).toHaveTextContent('$ 14.880.000');
    expect(within(tarjetas[0]).getByTestId('poliza-vence')).toHaveTextContent('01 Feb 2027');
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('estado=vencida&vista=tarjetas');
    // Cambiar de vista no vuelve a consultar: los filtros y la búsqueda siguen iguales.
    expect(vi.mocked(api.listarPolizas).mock.calls.length).toBe(llamadas);
    expect(screen.queryByTestId('poliza-fila')).not.toBeInTheDocument();

    await usuario.click(screen.getByTestId('vista-tabla'));
    expect(await screen.findAllByTestId('poliza-fila')).toHaveLength(3);
  });

  it('CA-5 · etiquetas NUEVA y RENOV', async () => {
    montar();
    const filas = await screen.findAllByTestId('poliza-fila');
    expect(within(filas[0]).getByTestId('poliza-tag-nueva')).toHaveTextContent('NUEVA');
    expect(within(filas[0]).queryByTestId('poliza-tag-renov')).not.toBeInTheDocument();
    expect(within(filas[1]).getByTestId('poliza-tag-renov')).toHaveTextContent('RENOV');
    expect(within(filas[2]).queryByTestId('poliza-tag-nueva')).not.toBeInTheDocument();
  });

  it('CA-6 · la casilla no navega y la fila abre el detalle con los filtros', async () => {
    const usuario = userEvent.setup();
    montar('Asesor comercial', '/polizas?estado=vigente');
    const filas = await screen.findAllByTestId('poliza-fila');

    await usuario.click(within(filas[0]).getByTestId('poliza-casilla'));
    expect(within(filas[0]).getByTestId('poliza-casilla')).toBeChecked();
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('1 seleccionada');
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/polizas?estado=vigente');

    await usuario.click(filas[1]);
    expect(await screen.findByText('detalle 2 desde ?estado=vigente')).toBeInTheDocument();
  });

  it('CA-6 · una tarjeta y el botón de ver también abren el detalle', async () => {
    const usuario = userEvent.setup();
    montar('Asesor comercial', '/polizas?vista=tarjetas');
    const tarjetas = await screen.findAllByTestId('poliza-tarjeta');
    await usuario.click(tarjetas[2]);
    expect(await screen.findByText(/detalle 3/)).toBeInTheDocument();
  });

  it('CA-6 · el botón de ver de la fila abre el detalle', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('poliza-fila');
    await usuario.click(screen.getByRole('button', { name: 'Ver la póliza AUT-4451-08' }));
    expect(await screen.findByText(/detalle 3/)).toBeInTheDocument();
  });

  it('CA-7 · estado vacío con "Limpiar filtros"', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarPolizas).mockResolvedValueOnce(pagina([], { total: 0 }));
    montar('Asesor comercial', '/polizas?estado=nueva&aseguradora=3&ramo=4');

    const vacio = await screen.findByTestId('polizas-vacio');
    expect(vacio).toHaveTextContent('Ninguna póliza cumple los filtros');
    await usuario.click(screen.getByTestId('btn-limpiar-filtros'));

    await waitFor(() =>
      expect(ultimaLlamada()).toMatchObject({ estado: [], aseguradora: { valores: [], excluir: false }, ramo: { valores: [], excluir: false } }),
    );
    expect(await screen.findAllByTestId('poliza-fila')).toHaveLength(3);
    expect(screen.getByTestId('ubicacion')).toHaveTextContent(/^\/polizas$/);
  });

  it('sin filtros y sin pólizas no ofrece limpiar', async () => {
    vi.mocked(api.listarPolizas).mockResolvedValueOnce(pagina([], { total: 0, total_agencia: 0 }));
    montar();
    expect(await screen.findByTestId('polizas-vacio')).toHaveTextContent('No hay pólizas para mostrar');
    expect(screen.queryByTestId('btn-limpiar-filtros')).not.toBeInTheDocument();
  });

  it('RN-4 · paginación del lado del servidor y vuelta a la página 1 al buscar', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarPolizas).mockResolvedValue(
      pagina([filaPoliza(1)], { total: 30, paginas: 2, pagina: 1 }),
    );
    montar();
    await screen.findAllByTestId('poliza-fila');
    expect(screen.getByText('Mostrando 1 de 30 pólizas')).toBeInTheDocument();

    await usuario.click(screen.getByTestId('polizas-pagina-siguiente'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ pagina: 2 }));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('pagina=2');

    act(() => fijarBusqueda('cerros'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ q: 'cerros', pagina: 1 }));
  });

  it('error del API con reintento', async () => {
    const usuario = userEvent.setup();
    const { ApiError } = await import('../../api/client');
    vi.mocked(api.listarPolizas).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falló el servidor' }));
    montar();
    expect(await screen.findByTestId('polizas-error')).toHaveTextContent('Falló el servidor');
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findAllByTestId('poliza-fila')).toHaveLength(3);
  });

  it('HU-020 + HU-049 · "Crear póliza" sólo para quien puede crear (no el asesor comercial)', async () => {
    montar('Asesor comercial');
    await screen.findAllByTestId('poliza-fila');
    expect(screen.queryByTestId('btn-crear-poliza')).not.toBeInTheDocument();
  });

  it('seleccionar todas y limpiar la selección', async () => {
    const usuario = userEvent.setup();
    montar('Administrador');
    await screen.findAllByTestId('poliza-fila');
    expect(screen.getByTestId('btn-crear-poliza')).toBeInTheDocument();
    await usuario.click(screen.getByRole('checkbox', { name: 'Seleccionar todas' }));
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('3 seleccionadas');
    await usuario.click(screen.getByRole('checkbox', { name: 'Seleccionar todas' }));
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('0 seleccionadas');
    await usuario.click(screen.getByRole('checkbox', { name: 'Seleccionar todas' }));
    await usuario.click(screen.getByRole('button', { name: 'Limpiar' }));
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('0 seleccionadas');
  });
});

describe('api/polizas · utilidades', () => {
  it('lee y escribe los filtros de la URL ignorando valores inválidos', () => {
    const leido = api.leerListado(
      new URLSearchParams('estado=x&aseguradora=-1&ramo=4&documentos=otros&vista=otra&pagina=0'),
    );
    expect(leido).toEqual({
      estado: [],
      aseguradora: { valores: [], excluir: false },
      ramo: { valores: [4], excluir: false },
      documentos: null,
      vista: 'tabla',
      pagina: 1,
    });
    expect(api.escribirListado({ ...leido, estado: ['nueva'], vista: 'tarjetas', pagina: 3 }).toString()).toBe(
      'estado=nueva&ramo=4&vista=tarjetas&pagina=3',
    );
    // HU-032: el filtro de documentos pendientes también viaja en la URL.
    const pendientes = api.leerListado(new URLSearchParams('documentos=pendientes'));
    expect(pendientes.documentos).toBe('pendientes');
    expect(api.escribirListado(pendientes).toString()).toBe('documentos=pendientes');
  });

  it('clase y color por estado de vigencia', () => {
    expect(api.claseDeVigencia('Vigente')).toBe('st-vigente');
    expect(api.claseDeVigencia('Cancelada')).toBe('st-off');
    expect(api.colorDeVigencia('Por vencer')).toBe('var(--amb)');
    expect(api.colorDeVigencia('Vencida')).toBe('var(--red)');
    expect(api.colorDeVigencia('Vigente')).toBe('var(--grn)');
    expect(api.colorDeVigencia('Renovada')).toBe('var(--mut)');
    // HU-064: la vencida no renovable va en gris, no en rojo.
    expect(api.claseDeVigencia('No renovable')).toBe('st-off');
    expect(api.colorDeVigencia('No renovable')).toBe('var(--mut)');
  });

  it('HU-064: chip «No renovables» con su conteo y en la URL', () => {
    expect(api.leerListado(new URLSearchParams('estado=no_renovable')).estado).toEqual(['no_renovable']);
  });

  it('fecha de un día sin correrla por la zona horaria', () => {
    expect(api.fechaDeDia('2026-01-01')).toBe('01 Ene 2026');
    expect(api.fechaDeDia('2026-12-31')).toBe('31 Dic 2026');
    expect(api.fechaDeDia('2026-13-01')).toBe('');
    expect(api.fechaDeDia('no')).toBe('');
  });
});

describe('HU-003 · búsqueda global en el listado', () => {
  it('RN-1 · con un solo carácter no se aplica la búsqueda', async () => {
    montar();
    await screen.findAllByTestId('poliza-fila');
    const llamadas = vi.mocked(api.listarPolizas).mock.calls.length;
    act(() => fijarBusqueda('a'));
    await new Promise((r) => setTimeout(r, 350));
    expect(vi.mocked(api.listarPolizas).mock.calls.length).toBe(llamadas);
  });

  it('CA-3 · estado vacío con el texto buscado y "Limpiar búsqueda"', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('poliza-fila');
    vi.mocked(api.listarPolizas).mockResolvedValueOnce(pagina([], { total: 0 }));
    act(() => fijarBusqueda('zzz'));

    expect(await screen.findByTestId('polizas-vacio')).toHaveTextContent('Ninguna póliza coincide con "zzz"');
    expect(screen.queryByTestId('btn-limpiar-filtros')).not.toBeInTheDocument();
    await usuario.click(screen.getByTestId('btn-limpiar-busqueda'));

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ q: '' }));
    expect(await screen.findAllByTestId('poliza-fila')).toHaveLength(3);
  });

  it('CA-3 · con filtros activos ofrece limpiar ambos', async () => {
    vi.mocked(api.listarPolizas).mockResolvedValue(pagina([], { total: 0 }));
    montar('Asesor comercial', '/polizas?estado=vencida');
    act(() => fijarBusqueda('zzz'));
    await waitFor(() => expect(screen.getByTestId('polizas-vacio')).toHaveTextContent('coincide con "zzz"'));
    expect(screen.getByTestId('btn-limpiar-busqueda')).toBeInTheDocument();
    expect(screen.getByTestId('btn-limpiar-filtros')).toBeInTheDocument();
  });
});


describe('HU-024 · selección en pólizas', () => {
  it('CA-1 · tres filas: "3 seleccionadas" en la barra y en el encabezado', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('poliza-casilla');
    for (const c of casillas) await u.click(c);
    expect(screen.getByTestId('bulk-conteo')).toHaveTextContent('3 seleccionadas');
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('3 seleccionadas');
  });

  it('CA-2 · el encabezado marca la página e indica que son todas', async () => {
    const u = userEvent.setup();
    montar();
    await screen.findAllByTestId('poliza-fila');
    await u.click(screen.getByTestId('sel-todas'));
    expect(screen.getByTestId('bulk-todas')).toHaveTextContent('todas las de esta página');
  });

  it('RN-1 · cambiar de chip con selección avisa; seguir aplica el filtro', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('poliza-casilla');
    await u.click(casillas[0]);
    await u.click(screen.getByTestId('chip-vencida'));
    expect(screen.getByTestId('aviso-seleccion')).toBeInTheDocument();
    expect(screen.getByTestId('ubicacion').textContent).toBe('/polizas');

    await u.click(screen.getByTestId('btn-conservar-seleccion'));
    expect(screen.getByTestId('ubicacion').textContent).toBe('/polizas');
    expect(casillas[0]).toBeChecked();

    await u.click(screen.getByTestId('chip-vencida'));
    await u.click(screen.getByTestId('btn-seguir-sin-seleccion'));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/polizas?estado=vencida');
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('0 seleccionadas');
  });

  it('RN-1 · cambiar la vista no es un cambio de filtro y conserva la selección', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('poliza-casilla');
    await u.click(casillas[0]);
    await u.click(screen.getByTestId('vista-tarjetas'));
    expect(screen.queryByTestId('aviso-seleccion')).not.toBeInTheDocument();
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('1 seleccionada');
  });

  it('D2 · una búsqueda global nueva vacía la selección y lo avisa', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('poliza-casilla');
    await u.click(casillas[0]);
    act(() => fijarBusqueda('allianz'));
    expect(await screen.findByTestId('aviso-seleccion-limpiada')).toHaveTextContent('cambió la búsqueda');
    expect(screen.getByTestId('polizas-conteo')).toHaveTextContent('0 seleccionadas');
    await u.click((await screen.findAllByTestId('poliza-casilla'))[0]);
    expect(screen.queryByTestId('aviso-seleccion-limpiada')).not.toBeInTheDocument();
  });

  it('RN-1 · la paginación con selección también avisa', async () => {
    const u = userEvent.setup();
    vi.mocked(api.listarPolizas).mockResolvedValue(pagina([filaPoliza(1)], { total: 60, paginas: 3 }));
    montar();
    await u.click(await screen.findByTestId('poliza-casilla'));
    await u.click(screen.getByTestId('polizas-pagina-siguiente'));
    expect(screen.getByTestId('aviso-seleccion')).toBeInTheDocument();
    await u.click(screen.getByTestId('btn-seguir-sin-seleccion'));
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ pagina: 2 }));
  });
});

describe('HU-025 · exportar desde el listado de pólizas', () => {
  it('CA-1 · "Exportar" abre el diálogo con el total del filtro actual', async () => {
    const u = userEvent.setup();
    montar('Asesor comercial', '/polizas?estado=vencida');
    await screen.findAllByTestId('poliza-fila');
    await u.click(screen.getByTestId('btn-exportar'));
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('Se exportarán 3 pólizas del filtro actual');
  });

  it('CA-2 · "Exportar" de la barra usa la selección', async () => {
    const u = userEvent.setup();
    montar();
    const casillas = await screen.findAllByTestId('poliza-casilla');
    await u.click(casillas[0]);
    await u.click(screen.getByTestId('bulk-accion-exportar'));
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('Se exportará la póliza seleccionada');
    await u.click(screen.getByTestId('btn-cancelar-exportar'));
    expect(screen.queryByTestId('exportar-dialogo')).not.toBeInTheDocument();
  });

  it('CA-5 · sin pólizas el diálogo avisa', async () => {
    const u = userEvent.setup();
    vi.mocked(api.listarPolizas).mockResolvedValue(pagina([]));
    montar();
    await screen.findByTestId('polizas-vacio');
    await u.click(screen.getByTestId('btn-exportar'));
    expect(screen.getByTestId('exportar-aviso')).toHaveTextContent('No hay registros para exportar');
  });
});

describe('HU-026 · "Enviar aviso de vencimiento" en la barra', () => {
  it('el asesor la ve y pide confirmación con el número de pólizas', async () => {
    const u = userEvent.setup();
    montar('Asesor comercial');
    const casillas = await screen.findAllByTestId('poliza-casilla');
    await u.click(casillas[0]);
    await u.click(casillas[1]);
    await u.click(screen.getByTestId('bulk-accion-enviar_aviso'));
    expect(screen.getByTestId('confirmar-lote-texto')).toHaveTextContent(
      'Se aplicará «Enviar aviso de vencimiento» a 2 pólizas.',
    );
    expect(screen.getByTestId('confirmar-lote-texto')).toHaveTextContent('sin autorización de datos');
  });

  it.each(['Cobros', 'Perfil desconocido'])('%s no la ve (HU-024 RN-2)', async (rol) => {
    const u = userEvent.setup();
    montar(rol);
    await u.click((await screen.findAllByTestId('poliza-casilla'))[0]);
    expect(screen.getByTestId('bulkbar')).toBeInTheDocument();
    expect(screen.queryByTestId('bulk-accion-enviar_aviso')).not.toBeInTheDocument();
  });
});


describe('HU-032 · documentos pendientes en el listado', () => {
  const PENDIENTES = [
    { tipo: 'poliza' as const, etiqueta: 'Póliza' },
    { tipo: 'cedula' as const, etiqueta: 'Cédula' },
  ];

  it('marca la fila con los documentos que faltan', async () => {
    vi.mocked(api.listarPolizas).mockResolvedValue(
      pagina([filaPoliza(1, { documentos_pendientes: PENDIENTES }), filaPoliza(2)]),
    );
    montar();

    const filas = await screen.findAllByTestId('poliza-fila');
    const marca = within(filas[0]).getByTestId('poliza-tag-documentos');
    expect(marca).toHaveTextContent('DOCS');
    expect(marca).toHaveAttribute('title', 'Documentos pendientes: Póliza y Cédula');
    expect(within(filas[1]).queryByTestId('poliza-tag-documentos')).toBeNull();
  });

  it('el filtro «Documentos pendientes» se aplica y queda en la URL', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('poliza-fila');

    await usuario.selectOptions(screen.getByTestId('poliza-filtro-documentos'), 'pendientes');

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ documentos: 'pendientes', pagina: 1 }));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/polizas?documentos=pendientes');
  });

  it('la vista de tarjetas también muestra la marca', async () => {
    vi.mocked(api.listarPolizas).mockResolvedValue(pagina([filaPoliza(1, { documentos_pendientes: PENDIENTES })]));
    montar('Asesor comercial', '/polizas?vista=tarjetas');

    const tarjeta = await screen.findByTestId('poliza-tarjeta');
    expect(within(tarjeta).getByTestId('poliza-tag-documentos')).toBeInTheDocument();
  });
});

describe('HU-047 · filtros múltiples del listado de pólizas', () => {
  it('varios chips, varios ramos y excluir aseguradoras, en la URL y con «Limpiar filtros»', async () => {
    const usuario = userEvent.setup();
    montar('Asesor comercial', '/polizas?ramo=2&ramo=4');
    await screen.findAllByTestId('poliza-fila');
    expect(screen.getByTestId('poliza-filtro-ramo')).toHaveTextContent('2 ramos');
    expect(ultimaLlamada()).toMatchObject({ ramo: { valores: [2, 4], excluir: false } });

    await usuario.click(screen.getByTestId('chip-vigente'));
    await usuario.click(screen.getByTestId('chip-por_vencer'));
    await elegirEnFiltro(usuario, 'poliza-filtro-aseguradora', ['Allianz'], { excluir: true });

    await waitFor(() =>
      expect(ultimaLlamada()).toMatchObject({
        estado: ['vigente', 'por_vencer'],
        aseguradora: { valores: [1], excluir: true },
      }),
    );
    expect(screen.getByTestId('ubicacion')).toHaveTextContent(
      'estado=vigente&estado=por_vencer&aseguradora_excluir=1&ramo=2&ramo=4',
    );
    expect(screen.getByTestId('poliza-filtro-aseguradora')).toHaveTextContent('Todas menos Allianz Seguros');
    expect(screen.getByTestId('filtros-activos')).toHaveTextContent('3 filtros activos');

    await usuario.click(screen.getByTestId('filtros-limpiar'));
    await waitFor(() => expect(screen.getByTestId('ubicacion')).toHaveTextContent(/^\/polizas$/));
  });
});
