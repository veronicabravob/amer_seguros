/** HU-038 — el tablero renovado conectado al API. */

import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api/tablero';
import { ApiError } from '../api/client';
import { ConSesion } from '../test/sesion';
import { usuarioDePrueba } from '../test/usuario';
import DashboardPage from './DashboardPage';

vi.mock('../api/tablero', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api/tablero')>()),
  obtenerResumen: vi.fn(),
  obtenerOpciones: vi.fn(),
}));

const MESES = ['Dic', 'Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov'];

function serie(primas: number[] = [0, 1, 2, 3, 4, 9, 5, 2, 3, 3, 3, 5], conComision = true): api.MesProduccion[] {
  return MESES.map((etiqueta, i) => {
    const mes = i === 0 ? '2025-12' : `2026-${String(i).padStart(2, '0')}`;
    return {
      mes,
      etiqueta,
      polizas: primas[i] * 10,
      renovaciones: 0,
      prima: `${primas[i] * 100_000_000}.00`,
      comision: conComision ? `${primas[i] * 15_000_000}.00` : null,
      actual: i === 11,
    };
  });
}

function grupos(nombres: string[]): api.Grupo[] {
  return nombres.map((nombre, i) => ({
    nombre,
    otros: nombre === 'Otros' ? 4 : 0,
    polizas: 10 - i,
    prima: `${(10 - i) * 100_000_000}.00`,
    comision: '1000.00',
    porcentaje: 30 - i * 4,
  }));
}

function resumen(extra: Partial<api.Resumen> = {}): api.Resumen {
  return {
    fecha_corte: '2026-11-29',
    alcance: 'agencia',
    indicadores: {
      polizas_vigentes: { valor: 1047, anterior: 958, variacion: 9.3 },
      primas_mes: { valor: '524817649.78', anterior: '288711885.82', variacion: 81.8, polizas: 99 },
      comisiones_mes: { valor: '117992167.65', anterior: '43894508.68', variacion: -12.5 },
      cartera: { saldo: '3962222203.87', vencido: '3254103316.09', cuotas_vencidas: 1184 },
      renovaciones: { polizas: 58, prima: '80695735.91', vencidas_sin_renovar: 10 },
    },
    produccion: { serie: serie(), prima_total: '4000000000.00' },
    renovaciones: {
      ventanas: [
        { desde: 0, hasta: 30, polizas: 58, prima: '80695735.91' },
        { desde: 31, hasta: 60, polizas: 89, prima: '320008503.94' },
        { desde: 61, hasta: 90, polizas: 116, prima: '272093450.92' },
      ],
      resultado: { dias: 90, renovadas: 1, sin_renovar: 1, no_renovables: 1, porcentaje_renovado: 33.3 },
    },
    cartera: {
      saldo: '1000.00',
      tramos: [
        { clave: 'al_dia', etiqueta: 'Al día', saldo: '500.00', cuotas: 5, porcentaje: 50 },
        { clave: 'd1_30', etiqueta: '1–30 días', saldo: '200.00', cuotas: 2, porcentaje: 20 },
        { clave: 'd31_60', etiqueta: '31–60 días', saldo: '0.00', cuotas: 0, porcentaje: 0 },
        { clave: 'd60', etiqueta: 'Más de 60 días', saldo: '300.00', cuotas: 1, porcentaje: 30 },
      ],
    },
    composicion: {
      aseguradoras: grupos(['Solidaria', 'Sura', 'Otros']),
      ramos: grupos(['Autos', 'Cumplimiento']),
      vendedores: grupos(['Agencia Norte']),
    },
    para_hoy: {
      vencidas: 38,
      por_vencer: 58,
      cuotas_vencidas: { cuotas: 1184, saldo: '3254103316.09' },
      compromisos: {
        total: 5,
        elementos: [
          { poliza_id: 7, numero: 'AUT-1', cliente: 'Cliente Uno', saldo: '1190000.00', fecha: '2026-11-25' },
          { poliza_id: 8, numero: 'AUT-2', cliente: 'Cliente Dos', saldo: '990000.00', fecha: '2026-11-26' },
          { poliza_id: 9, numero: 'AUT-3', cliente: 'Cliente Tres', saldo: '90000.00', fecha: '2026-11-29' },
        ],
      },
    },
    ...extra,
  };
}

function vacio(): api.Resumen {
  const base = resumen();
  return {
    ...base,
    indicadores: {
      polizas_vigentes: { valor: 0, anterior: 0, variacion: null },
      primas_mes: { valor: '0.00', anterior: '0.00', variacion: null, polizas: 0 },
      comisiones_mes: { valor: '0.00', anterior: '0.00', variacion: null },
      cartera: { saldo: '0.00', vencido: '0.00', cuotas_vencidas: 0 },
      renovaciones: { polizas: 0, prima: '0.00', vencidas_sin_renovar: 0 },
    },
    produccion: { serie: serie(Array(12).fill(0)), prima_total: '0.00' },
    renovaciones: {
      ventanas: base.renovaciones.ventanas.map((v) => ({ ...v, polizas: 0, prima: '0.00' })),
      resultado: { dias: 90, renovadas: 0, sin_renovar: 0, no_renovables: 0, porcentaje_renovado: null },
    },
    cartera: { saldo: '0.00', tramos: base.cartera!.tramos.map((t) => ({ ...t, saldo: '0.00', cuotas: 0, porcentaje: 0 })) },
    composicion: { aseguradoras: [], ramos: [], vendedores: [] },
    para_hoy: { vencidas: 0, por_vencer: 0, cuotas_vencidas: { cuotas: 0, saldo: '0.00' }, compromisos: { total: 0, elementos: [] } },
  };
}

function Ruta() {
  const { pathname, search } = useLocation();
  return <div data-testid="ruta">{pathname + search}</div>;
}

function montar(rol = 'Administrador', ruta = '/dashboard') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="*" element={<Ruta />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerResumen).mockReset();
  vi.mocked(api.obtenerResumen).mockResolvedValue(resumen());
  vi.mocked(api.obtenerOpciones).mockReset();
  vi.mocked(api.obtenerOpciones).mockResolvedValue({
    aseguradoras: [
      { id: 1, nombre: 'Allianz' },
      { id: 2, nombre: 'Bolívar' },
    ],
    ramos: [{ id: 7, nombre: 'Autos · Livianos' }],
    vendedores: [{ id: 3, nombre: 'Agencia Norte' }],
  });
});

describe('HU-038 · indicadores', () => {
  it('muestra los cinco indicadores del API con su comparación', async () => {
    montar();
    expect(await screen.findByTestId('kpi-vigentes-valor')).toHaveTextContent('1.047');
    expect(screen.getByTestId('kpi-vigentes-nota')).toHaveTextContent('▲ 9,3% vs cierre de oct');
    expect(screen.getByTestId('kpi-vigentes-nota')).toHaveClass('up');
    expect(screen.getByTestId('kpi-primas-valor')).toHaveTextContent('$524,8M');
    expect(screen.getByTestId('kpi-primas-valor')).toHaveAttribute('title', '$ 524.817.650');
    expect(screen.getByTestId('kpi-primas')).toHaveTextContent('99 pólizas');
    expect(screen.getByTestId('kpi-primas-nota')).toHaveTextContent('▲ 81,8% vs 1–29 oct');
    expect(screen.getByTestId('kpi-comisiones-nota')).toHaveTextContent('▼ 12,5% vs 1–29 oct');
    expect(screen.getByTestId('kpi-comisiones-nota')).toHaveClass('dn');
    expect(screen.getByTestId('kpi-cartera-valor')).toHaveTextContent('$3.962,2M');
    expect(screen.getByTestId('kpi-cartera-nota')).toHaveTextContent('$3.254,1M vencido (82%)');
    expect(screen.getByTestId('kpi-renovaciones-valor')).toHaveTextContent('58');
    expect(screen.getByTestId('kpi-renovaciones')).toHaveTextContent('$80,7M en prima');
    expect(screen.getByTestId('kpi-renovaciones-nota')).toHaveTextContent('10 vencidas sin renovar');
    expect(api.obtenerResumen).toHaveBeenCalledTimes(1);
  });

  it('muestra "…" mientras carga', () => {
    vi.mocked(api.obtenerResumen).mockReturnValue(new Promise(() => {}));
    montar();
    expect(screen.getByTestId('kpis')).toHaveAttribute('aria-busy', 'true');
    expect(screen.getAllByText('…')).toHaveLength(5);
    expect(screen.getByTestId('tablero-alcance')).toHaveTextContent('Cargando…');
  });

  it('sin permisos de comisiones ni de cobros no hay esas tarjetas ni la cartera', async () => {
    const base = resumen();
    vi.mocked(api.obtenerResumen).mockResolvedValue({
      ...base,
      indicadores: { ...base.indicadores, comisiones_mes: null, cartera: null },
      cartera: null,
      produccion: { ...base.produccion, serie: serie(undefined, false) },
      para_hoy: { ...base.para_hoy, cuotas_vencidas: null, compromisos: null },
    });
    montar('Asesor comercial');
    await screen.findByTestId('kpi-vigentes');
    expect(screen.queryByTestId('kpi-comisiones')).not.toBeInTheDocument();
    expect(screen.queryByTestId('kpi-cartera')).not.toBeInTheDocument();
    expect(screen.queryByTestId('cartera')).not.toBeInTheDocument();
    expect(screen.queryByTestId('hoy-cuotas')).not.toBeInTheDocument();
    expect(screen.queryByTestId('hoy-compromisos')).not.toBeInTheDocument();
    expect(screen.queryByText('Comisiones')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-crear-poliza')).not.toBeInTheDocument();
  });

  it('cartera sin vencido dice "Sin saldo vencido"; sin variación no hay nota', async () => {
    const base = resumen();
    vi.mocked(api.obtenerResumen).mockResolvedValue({
      ...base,
      indicadores: {
        ...base.indicadores,
        polizas_vigentes: { valor: 3, anterior: 0, variacion: null },
        cartera: { saldo: '1000.00', vencido: '0.00', cuotas_vencidas: 0 },
        renovaciones: { polizas: 1, prima: '10.00', vencidas_sin_renovar: 0 },
      },
    });
    montar();
    expect(await screen.findByTestId('kpi-cartera-nota')).toHaveTextContent('Sin saldo vencido');
    expect(screen.queryByTestId('kpi-vigentes-nota')).not.toBeInTheDocument();
    expect(screen.queryByTestId('kpi-renovaciones-nota')).not.toBeInTheDocument();
  });

  it('el asesor ve el resumen de su cartera', async () => {
    vi.mocked(api.obtenerResumen).mockResolvedValue({ ...resumen(), alcance: 'propia' });
    montar('Asesor comercial');
    expect(await screen.findByText('Resumen de tu cartera')).toBeInTheDocument();
    expect(screen.getByTestId('tablero-alcance')).toHaveTextContent('Corte al 29 de noviembre de 2026 · sólo tus pólizas');
  });

  it('un error muestra el mensaje y "Reintentar" vuelve a consultar', async () => {
    vi.mocked(api.obtenerResumen).mockRejectedValueOnce(
      new ApiError(500, { codigo: 'error', mensaje: 'Falla del servidor' }),
    );
    montar();
    expect(await screen.findByTestId('tablero-error')).toHaveTextContent('Falla del servidor');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByTestId('kpi-vigentes')).toBeInTheDocument();
    expect(api.obtenerResumen).toHaveBeenCalledTimes(2);
  });
});

describe('HU-038 · producción de doce meses', () => {
  it('doce meses con el actual resaltado y su lectura arriba', async () => {
    montar();
    const nov = await screen.findByTestId('prod-mes-2026-11');
    expect(screen.getAllByTestId(/^prod-mes-/)).toHaveLength(12);
    expect(nov).toHaveClass('hoy');
    expect(nov).toHaveAttribute('aria-pressed', 'true');
    expect(nov).toHaveAccessibleName(
      'noviembre 2026: $ 500.000.000 en primas, $ 75.000.000 en comisiones, 50 pólizas',
    );
    expect(screen.getByTestId('produccion-lectura')).toHaveTextContent('Noviembre 2026 (en curso)');
    expect(screen.getByTestId('prod-mes-2026-05').querySelector('.tb-b.pri')).toHaveStyle({ height: '90%' });
    expect(screen.getByTestId('prod-mes-2025-12').querySelector('.tb-b.pri')).toHaveStyle({ height: '0%' });
  });

  it('al señalar un mes la lectura muestra ese mes', async () => {
    montar();
    const mayo = await screen.findByTestId('prod-mes-2026-05');
    await userEvent.hover(mayo);
    const lectura = screen.getByTestId('produccion-lectura');
    expect(lectura).toHaveTextContent('Mayo 2026');
    expect(lectura).toHaveTextContent('$900M en primas');
    expect(lectura).toHaveTextContent('$135M en comisiones');
    expect(lectura).toHaveTextContent('90 pólizas');
    await userEvent.unhover(mayo);
    expect(screen.getByTestId('produccion-lectura')).toHaveTextContent('Noviembre 2026');
    await userEvent.click(screen.getByTestId('prod-mes-2026-02'));
    expect(screen.getByTestId('produccion-lectura')).toHaveTextContent('Febrero 2026');
  });
});

describe('HU-038 · Para hoy', () => {
  it('conteos con enlace al listado filtrado', async () => {
    montar();
    expect(await screen.findByTestId('hoy-vencidas-valor')).toHaveTextContent('38');
    expect(screen.getByTestId('hoy-por-vencer-valor')).toHaveTextContent('58');
    expect(screen.getByTestId('hoy-cuotas')).toHaveTextContent('$3.254,1M en mora');
    expect(screen.getByTestId('hoy-cuotas-valor')).toHaveTextContent('1.184');
    expect(screen.getByTestId('hoy-vencidas')).toHaveAttribute('href', '/polizas?estado=vencida');
    expect(screen.getByTestId('hoy-cuotas')).toHaveAttribute('href', '/cobros?estado=vencida');
    await userEvent.click(screen.getByTestId('hoy-por-vencer'));
    expect(screen.getByTestId('ruta')).toHaveTextContent('/polizas?estado=por_vencer');
  });

  it('hasta tres compromisos de cobro con el total y enlace a la bitácora', async () => {
    montar();
    expect(await screen.findByTestId('hoy-compromisos-valor')).toHaveTextContent('5');
    const filas = screen.getAllByTestId('hoy-compromiso');
    expect(filas).toHaveLength(3);
    expect(within(filas[0]).getByText('AUT-1')).toBeInTheDocument();
    expect(filas[0]).toHaveAttribute('href', '/polizas/7?tab=cobros');
    expect(screen.getByTestId('hoy-compromisos')).toHaveTextContent('y 2 más');
  });

  it('HU-060 CA-2 · cuotas por vencer en 10 días con su saldo y enlace al atajo de Por cobrar', async () => {
    vi.mocked(api.obtenerResumen).mockResolvedValue({
      ...resumen(),
      para_hoy: { ...resumen().para_hoy, cuotas_por_vencer: { cuotas: 14, saldo: '4200000.00', dias: 10 } },
    });
    montar();
    const fila = await screen.findByTestId('para-hoy-cuotas-por-vencer');
    expect(fila).toHaveTextContent('Cuotas por vencer (10 días)');
    expect(fila).toHaveTextContent('por cobrar');
    expect(screen.getByTestId('para-hoy-cuotas-por-vencer-valor')).toHaveTextContent('14');
    expect(fila).toHaveAttribute('href', '/cobros?proximos=10');
  });

  it('HU-060 · sin cobros.ver (null) no hay tarjeta de cuotas por vencer', async () => {
    vi.mocked(api.obtenerResumen).mockResolvedValue({
      ...resumen(),
      para_hoy: { ...resumen().para_hoy, cuotas_por_vencer: null },
    });
    montar();
    await screen.findByTestId('hoy-vencidas');
    expect(screen.queryByTestId('para-hoy-cuotas-por-vencer')).not.toBeInTheDocument();
  });

  it('un conteo en cero se ve atenuado', async () => {
    vi.mocked(api.obtenerResumen).mockResolvedValue({
      ...resumen(),
      para_hoy: { vencidas: 0, por_vencer: 2, cuotas_vencidas: null, compromisos: { total: 0, elementos: [] } },
    });
    montar();
    expect(await screen.findByTestId('hoy-vencidas')).toHaveClass('cero');
    expect(screen.getByTestId('hoy-por-vencer')).not.toHaveClass('cero');
    expect(screen.queryByText(/más$/)).not.toBeInTheDocument();
  });
});

describe('HU-038 · renovaciones, cartera y composición', () => {
  it('ventanas de renovación y resultado de 90 días', async () => {
    montar();
    const ventanas = await screen.findAllByTestId('renovacion-ventana');
    expect(ventanas).toHaveLength(3);
    expect(ventanas[1]).toHaveTextContent('31–60 días');
    expect(ventanas[1]).toHaveTextContent('89 pólizas · $320M');
    expect(screen.getByTestId('renovaciones-porcentaje')).toHaveTextContent('33,3 % renovado');
    expect(screen.getByTestId('resultado-sin-renovar')).toHaveTextContent('1 sin renovar');
  });

  it('cartera por edades con sus cuatro tramos', async () => {
    montar();
    expect(await screen.findByTestId('tramo-d60')).toHaveTextContent('Más de 60 días');
    expect(screen.getByTestId('tramo-d60')).toHaveTextContent('1 cuota');
    expect(screen.getByTestId('tramo-al_dia')).toHaveTextContent('5 cuotas');
    expect(screen.getByRole('img', { name: /Al día: \$ 500; 1–30 días: \$ 200/ })).toBeInTheDocument();
    expect(screen.getByTestId('cartera-ver')).toHaveAttribute('href', '/cobros');
  });

  it('composición por aseguradora, ramo y vendedor', async () => {
    montar();
    const nombres = async () => (await screen.findAllByTestId('grupo-nombre')).map((n) => n.textContent);
    expect(await nombres()).toEqual(['Solidaria', 'Sura', 'Otros (4)']);
    expect(screen.getAllByTestId('grupo-valores')[0]).toHaveTextContent('$1.000M · 30%');
    await userEvent.click(screen.getByTestId('composicion-ramos'));
    expect(await nombres()).toEqual(['Autos', 'Cumplimiento']);
    await userEvent.click(screen.getByTestId('composicion-vendedores'));
    expect(await nombres()).toEqual(['Agencia Norte']);
  });

  it('el asesor no tiene la vista por vendedor', async () => {
    const base = resumen();
    vi.mocked(api.obtenerResumen).mockResolvedValue({
      ...base,
      alcance: 'propia',
      composicion: { ...base.composicion, vendedores: null },
    });
    montar('Asesor comercial');
    await screen.findByTestId('composicion-aseguradoras');
    expect(screen.queryByTestId('composicion-vendedores')).not.toBeInTheDocument();
  });
});

describe('HU-038 · tablero sin datos', () => {
  it('ceros sin variación y un mensaje en cada bloque', async () => {
    vi.mocked(api.obtenerResumen).mockResolvedValue(vacio());
    montar();
    expect(await screen.findByTestId('kpi-vigentes-valor')).toHaveTextContent('0');
    expect(screen.queryByTestId('kpi-vigentes-nota')).not.toBeInTheDocument();
    expect(screen.queryByTestId('kpi-cartera-nota')).not.toBeInTheDocument();
    expect(screen.getByTestId('produccion-vacia')).toHaveTextContent('Aún no hay producción registrada');
    expect(screen.getByTestId('renovaciones-vacia')).toHaveTextContent('Sin renovaciones en los próximos 90 días');
    expect(screen.getByTestId('renovaciones-resultado')).toHaveTextContent('Ninguna póliza venció en ese periodo');
    expect(screen.queryByTestId('renovaciones-porcentaje')).not.toBeInTheDocument();
    expect(screen.getByTestId('cartera-vacia')).toHaveTextContent('No hay saldo por cobrar');
    expect(screen.getByTestId('composicion-vacia')).toHaveTextContent('Sin pólizas vigentes');
    expect(screen.getByTestId('para-hoy-vacio')).toHaveTextContent('No tienes pendientes por ahora');
  });
});

describe('HU-047 · filtros del tablero', () => {
  it('filtra por varias aseguradoras con la convención común y las lleva a la URL', async () => {
    montar();
    await screen.findByTestId('kpi-vigentes-valor');
    expect(screen.getByTestId('tablero-filtro-aseguradora')).toHaveTextContent('Todas las aseguradoras');
    expect(screen.queryByTestId('filtros-limpiar')).not.toBeInTheDocument();

    await userEvent.click(screen.getByTestId('tablero-filtro-aseguradora'));
    await userEvent.click(await screen.findByRole('option', { name: /Allianz/ }));
    await userEvent.click(screen.getByRole('option', { name: /Bolívar/ }));
    await userEvent.click(screen.getByTestId('tablero-filtro-aseguradora-excluir'));
    await userEvent.click(screen.getByTestId('tablero-filtro-aseguradora-aplicar'));

    expect(screen.getByTestId('tablero-filtro-aseguradora')).toHaveTextContent('Todas menos 2');
    expect(api.obtenerResumen).toHaveBeenLastCalledWith(
      expect.anything(),
      expect.objectContaining({ aseguradora: { valores: [1, 2], excluir: true } }),
    );
    expect(screen.getByTestId('filtros-activos')).toHaveTextContent('1 filtro activo');
    expect(api.obtenerOpciones).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByTestId('filtros-limpiar'));
    expect(screen.getByTestId('tablero-filtro-aseguradora')).toHaveTextContent('Todas las aseguradoras');
  });

  it('lee los filtros de la URL al recargar', async () => {
    montar('Administrador', '/dashboard?ramo=7&vendedor=3');
    expect(await screen.findByTestId('tablero-filtro-ramo')).toHaveTextContent('Autos · Livianos');
    expect(await screen.findByTestId('tablero-filtro-vendedor')).toHaveTextContent('Agencia Norte');
    expect(api.obtenerResumen).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({ ramo: { valores: [7], excluir: false }, vendedor: { valores: [3], excluir: false } }),
    );
  });

  it('con cartera propia no ofrece el filtro de vendedor', async () => {
    vi.mocked(api.obtenerResumen).mockResolvedValue({ ...resumen(), alcance: 'propia' });
    vi.mocked(api.obtenerOpciones).mockResolvedValue({ aseguradoras: [], ramos: [], vendedores: [] });
    montar('Asesor comercial');
    await screen.findByTestId('kpi-vigentes-valor');
    expect(screen.getByTestId('tablero-filtro-ramo')).toBeInTheDocument();
    expect(screen.queryByTestId('tablero-filtro-vendedor')).not.toBeInTheDocument();
  });
});
