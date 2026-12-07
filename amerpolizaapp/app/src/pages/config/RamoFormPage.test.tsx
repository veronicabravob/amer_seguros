/** HU-005 — formulario de ramo (CA-1 a CA-4, edición, RN-3). */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RamoFormPage from './RamoFormPage';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

const ASEGURADORAS = [
  { id: 1, nombre: 'AXA Colpatria Seguros', pct_iva: '19.00', activa: true },
  { id: 2, nombre: 'HDI Seguros', pct_iva: '16.00', activa: true },
];

/** HU-005 D13: el catálogo configurable de ramos principales (sólo activos). */
const PRINCIPALES = [
  { id: 1, nombre: 'Autos/Vehículos', activo: true, admite_beneficiario_oneroso: true, ramos: 2 },
  { id: 4, nombre: 'Vida', activo: true, admite_beneficiario_oneroso: false, ramos: 1 },
  { id: 30, nombre: 'Hogar', activo: true, admite_beneficiario_oneroso: false, ramos: 0 },
];

const RAMO = {
  id: 9,
  ramo_principal_id: 1,
  ramo_principal: 'Autos/Vehículos',
  subramo: 'Pesados',
  calcular_iva_gastos: false,
  aplica_iva: true,
  mostrar_mapa_oportunidad: true,
  activo: true,
  creado_en: '2026-11-10T10:00:00-05:00',
  comisiones: [
    {
      aseguradora_id: 2,
      aseguradora_nombre: 'HDI Seguros',
      aseguradora_pct_iva: '16.00',
      aseguradora_activa: true,
      pct: '12.00',
      gastos_defecto: '45000.00',
    },
    {
      aseguradora_id: 7,
      aseguradora_nombre: 'Vieja Seguros',
      aseguradora_pct_iva: '19.00',
      aseguradora_activa: false,
      pct: '10.00',
      gastos_defecto: '0.00',
    },
  ],
  aseguradora_principal: 'HDI Seguros',
  adicionales: 1,
};

/** Responde según la URL: aseguradoras activas, el ramo y lo que se envíe. */
function api(
  envio: (url: string, init: RequestInit) => Response = () => respuesta(201, RAMO),
  ramo: typeof RAMO = RAMO,
) {
  vi.mocked(fetch).mockImplementation(async (entrada, init) => {
    const url = String(entrada);
    if (url.startsWith('/api/aseguradoras')) return respuesta(200, ASEGURADORAS);
    if (url.startsWith('/api/parametros/ramos-principales')) return respuesta(200, PRINCIPALES);
    if (url === '/api/ramos/9' && (init?.method ?? 'GET') === 'GET') return respuesta(200, ramo);
    return envio(url, init ?? {});
  });
}

/** Elige el ramo principal por su nombre cuando el catálogo ya cargó. */
async function elegirPrincipal(nombre: string) {
  await screen.findByRole('option', { name: nombre });
  await userEvent.selectOptions(screen.getByTestId('campo-ramo_principal'), nombre);
}

function montar(ruta = '/configuracion/ramos/nuevo', rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/configuracion/ramos/nuevo" element={<RamoFormPage />} />
          <Route path="/configuracion/ramos" element={<div>listado</div>} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

const envios = () =>
  vi.mocked(fetch).mock.calls.filter(([, init]) => (init?.method ?? 'GET') !== 'GET');

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('alta', () => {
  it('CA-1 · sin ramo principal ni subramo no envía nada', async () => {
    api();
    montar();

    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    expect(screen.getByTestId('error-ramo_principal')).toHaveTextContent('Este campo es obligatorio');
    expect(screen.getByTestId('error-subramo')).toHaveTextContent('Este campo es obligatorio');
    expect(envios()).toEqual([]);
  });

  it('una fila sin aseguradora tampoco se envía', async () => {
    api();
    montar();
    await elegirPrincipal('Vida');
    await userEvent.type(screen.getByTestId('campo-subramo'), 'Grupo');

    await userEvent.click(screen.getByTestId('btn-agregar-comision'));
    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    expect(screen.getByTestId('error-comisiones')).toHaveTextContent(
      'Selecciona la aseguradora de cada fila',
    );
    expect(envios()).toEqual([]);
  });

  it('CA-2 y CA-4 · envía dos comisiones, las marcas y normaliza los números', async () => {
    api();
    montar();

    await elegirPrincipal('Autos/Vehículos');
    await userEvent.type(screen.getByTestId('campo-subramo'), 'Livianos');
    await userEvent.click(within(screen.getByTestId('switch-iva-gastos')).getByRole('switch'));
    // HU-015 CA-2: un ramo exento de IVA.
    await userEvent.click(within(screen.getByTestId('switch-aplica-iva')).getByRole('switch'));
    await userEvent.click(screen.getByTestId('btn-agregar-comision'));
    await userEvent.click(screen.getByTestId('btn-agregar-comision'));
    const selects = screen.getAllByTestId('comision-aseguradora');
    await waitFor(() => expect(within(selects[0]).getAllByRole('option')).toHaveLength(3));
    await userEvent.selectOptions(selects[0], '1');
    await userEvent.selectOptions(selects[1], '2');
    const pcts = screen.getAllByTestId('comision-pct');
    await userEvent.type(pcts[0], '15,5');
    await userEvent.type(pcts[1], '20');
    const gastos = screen.getAllByTestId('comision-gastos');
    await userEvent.clear(gastos[0]);
    await userEvent.type(gastos[0], '45.000');

    expect(screen.getByText('16.00%')).toBeInTheDocument();
    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    await screen.findByText('listado');
    const [url, init] = envios()[0];
    expect(url).toBe('/api/ramos');
    expect(JSON.parse(init!.body as string)).toEqual({
      ramo_principal_id: 1,
      subramo: 'Livianos',
      calcular_iva_gastos: true,
      aplica_iva: false,
      mostrar_mapa_oportunidad: true,
      comisiones: [
        { aseguradora_id: 1, pct: '15.5', gastos_defecto: '45000' },
        { aseguradora_id: 2, pct: '20', gastos_defecto: '0' },
      ],
    });
  });

  it('CA-3 · el 409 de combinación repetida se pinta en el subramo', async () => {
    api(() =>
      respuesta(409, {
        codigo: 'ramo_duplicado',
        mensaje: 'Ya existe un ramo con este ramo principal y subramo',
        campo: 'subramo',
      }),
    );
    montar();
    await elegirPrincipal('Vida');
    await userEvent.type(screen.getByTestId('campo-subramo'), 'Grupo');

    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    expect(await screen.findByTestId('error-subramo')).toHaveTextContent(
      'Ya existe un ramo con este ramo principal y subramo',
    );
  });

  it('quitar una fila la saca del envío', async () => {
    api();
    montar();
    await userEvent.click(screen.getByTestId('btn-agregar-comision'));

    await userEvent.click(screen.getByTestId('comision-quitar'));

    expect(screen.queryByTestId('comision-fila')).not.toBeInTheDocument();
  });
});

describe('ramo principal desde el catálogo (HU-005 D13)', () => {
  it('ofrece sólo los ramos principales activos que devuelve el API', async () => {
    api();
    montar();

    await screen.findByRole('option', { name: 'Hogar' });

    const opciones = within(screen.getByTestId('campo-ramo_principal')).getAllByRole('option');
    expect(opciones.map((o) => o.textContent)).toEqual([
      'Seleccionar…',
      'Autos/Vehículos',
      'Vida',
      'Hogar',
    ]);
    expect(vi.mocked(fetch).mock.calls.map(([u]) => String(u))).toContain(
      '/api/parametros/ramos-principales?activo=true',
    );
  });

  it('una línea creada en Configuración se puede elegir y viaja por su id', async () => {
    api();
    montar();
    await elegirPrincipal('Hogar');
    await userEvent.type(screen.getByTestId('campo-subramo'), 'Vivienda');

    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    await screen.findByText('listado');
    expect(JSON.parse(envios()[0][1]!.body as string)).toMatchObject({
      ramo_principal_id: 30,
      subramo: 'Vivienda',
    });
  });

  it('al editar conserva el ramo principal del ramo aunque esté inactivo', async () => {
    api(() => respuesta(200, RAMO), { ...RAMO, ramo_principal_id: 99, ramo_principal: 'Mascotas' });
    montar('/configuracion/ramos/nuevo?id=9');

    await waitFor(() => expect(screen.getByTestId('campo-ramo_principal')).toHaveValue('99'));
    expect(screen.getByRole('option', { name: 'Mascotas (inactivo)' })).toBeInTheDocument();
    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    await screen.findByText('listado');
    expect(JSON.parse(envios()[0][1]!.body as string)).toMatchObject({ ramo_principal_id: 99 });
  });
});

describe('edición', () => {
  it('precarga el ramo, incluida una aseguradora ya inactiva, y guarda con PUT', async () => {
    api(() => respuesta(200, RAMO));
    montar('/configuracion/ramos/nuevo?id=9');

    await waitFor(() => expect(screen.getByTestId('campo-subramo')).toHaveValue('Pesados'));
    const filas = screen.getAllByTestId('comision-fila');
    expect(filas).toHaveLength(2);
    expect(within(filas[1]).getByRole('option', { name: 'Vieja Seguros (inactiva)' })).toBeInTheDocument();
    expect(screen.getAllByTestId('comision-gastos')[0]).toHaveValue('45000');

    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    await screen.findByText('listado');
    expect(envios()[0][0]).toBe('/api/ramos/9');
    expect(envios()[0][1]).toMatchObject({ method: 'PUT' });
  });

  it('HU-049 D5 · el Técnico no ve comisiones ni gastos y sólo envía las aseguradoras', async () => {
    const sinComisiones = {
      ...RAMO,
      comisiones: RAMO.comisiones.map((c) => ({ ...c, pct: null, gastos_defecto: null })),
    };
    api(() => respuesta(200, sinComisiones), sinComisiones as unknown as typeof RAMO);
    montar('/configuracion/ramos/nuevo?id=9', 'Técnico');

    await waitFor(() => expect(screen.getByTestId('campo-subramo')).toHaveValue('Pesados'));
    expect(screen.getAllByTestId('comision-fila')).toHaveLength(2);
    expect(screen.queryByTestId('comision-pct')).toBeNull();
    expect(screen.queryByTestId('comision-gastos')).toBeNull();
    expect(screen.queryByText('% Comisión')).toBeNull();

    await userEvent.click(screen.getByTestId('btn-guardar-ramo'));

    await screen.findByText('listado');
    const cuerpo = JSON.parse(String(envios()[0][1]?.body));
    expect(cuerpo.comisiones).toEqual([{ aseguradora_id: 2 }, { aseguradora_id: 7 }]);
  });

  it('RN-3 · muestra el 409 al eliminar un ramo con pólizas', async () => {
    api(() =>
      respuesta(409, {
        codigo: 'ramo_con_polizas',
        mensaje: 'No se puede eliminar el ramo: tiene 2 pólizas asociadas. Inactívalo en su lugar.',
        campo: null,
      }),
    );
    montar('/configuracion/ramos/nuevo?id=9');
    await waitFor(() => expect(screen.getByTestId('campo-subramo')).toHaveValue('Pesados'));

    await userEvent.click(screen.getByTestId('btn-eliminar-ramo'));
    await userEvent.click(screen.getByTestId('btn-confirmar-eliminar'));

    expect(await screen.findByTestId('ramo-error')).toHaveTextContent('2 pólizas asociadas');
  });

  it('inactiva y elimina', async () => {
    api((_url, init) =>
      init.method === 'PATCH'
        ? respuesta(200, { ...RAMO, activo: false })
        : respuesta(204, null),
    );
    montar('/configuracion/ramos/nuevo?id=9');
    await waitFor(() => expect(screen.getByTestId('campo-subramo')).toHaveValue('Pesados'));

    await userEvent.click(screen.getByTestId('btn-estado-ramo'));
    await waitFor(() => expect(screen.getByTestId('btn-estado-ramo')).toHaveTextContent('Activar'));
    await userEvent.click(screen.getByTestId('btn-eliminar-ramo'));
    await userEvent.click(screen.getByTestId('btn-confirmar-eliminar'));

    await screen.findByText('listado');
    expect(envios().map(([u, i]) => `${i!.method} ${u}`)).toEqual([
      'PATCH /api/ramos/9/estado',
      'DELETE /api/ramos/9',
    ]);
  });

  it('un ramo inexistente muestra el error', async () => {
    vi.mocked(fetch).mockImplementation(async (entrada) =>
      String(entrada).startsWith('/api/aseguradoras')
        ? respuesta(200, [])
        : respuesta(404, { codigo: 'no_encontrado', mensaje: 'El recurso solicitado no existe' }),
    );
    montar('/configuracion/ramos/nuevo?id=999');

    expect(await screen.findByTestId('ramo-error')).toHaveTextContent('El recurso solicitado no existe');
  });
});
