/** HU-013 — detalle de la póliza conectado al API. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/polizas';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import PolizaDetailPage from './PolizaDetailPage';

// HU-029: la bitácora de cobro tiene sus propias pruebas (CobrosTab.test).
vi.mock('./expediente/CobrosTab', () => ({ default: () => <div data-testid="cobros" /> }));
vi.mock('./expediente/ArchivosTab', () => ({ default: () => <div data-testid="archivos-tab" /> }));

// HU-018: la tarjeta de comisión del vendedor tiene sus propias pruebas.
vi.mock('./ComisionVendedorCard', () => ({ default: () => <div data-testid="comision-vendedor" /> }));

vi.mock('../../api/polizas', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/polizas')>()),
  obtenerPoliza: vi.fn(),
  actividadDePoliza: vi.fn(),
  editarObservaciones: vi.fn(),
  cancelarPoliza: vi.fn(),
  motivosDeCancelacion: vi.fn(),
  propuestaCancelacion: vi.fn(),
  reactivarPoliza: vi.fn(),
}));

const parte = (extra: Partial<api.ParteApi> = {}): api.ParteApi => ({
  id: 1,
  nombre: 'Andina Construcciones SAS',
  tipo_documento: 'NIT',
  documento: '800.451.223-2',
  tipo_persona: 'Jurídica',
  ...extra,
});

function detalle(extra: Partial<api.PolizaDetalle> = {}): api.PolizaDetalle {
  return {
    id: 7,
    numero: '994-0024-14',
    tipo: 'Individual',
    riesgo: 'Contrato 024-2024',
    cliente_id: 1,
    cliente: 'Andina Construcciones SAS',
    documento: '800.451.223-2',
    aseguradora_id: 3,
    aseguradora: 'Berkley International Seguros',
    ramo_id: 2,
    ramo: 'Cumplimiento',
    prima_total: '14880000.00',
    fecha_inicio: '2026-11-17',
    fecha_fin: '2027-11-17',
    estado: 'Vigente',
    estado_vigencia: 'Vigente',
    dias_restantes: 355,
    avance: 3,
    etiqueta_dias: '355 días restantes',
    nueva: true,
    renovacion: false,
    asesor: 'Laura Gómez',
    documentos_pendientes: [],
    documentos: { exigidos: [], pendientes: [] },
    observaciones: '',
    cancelar: { disponible: true, motivo: '' },
    puede_cancelar: true,
    cancelacion: null,
    reactivar: { disponible: false, motivo: 'Sólo se reactivan pólizas canceladas' },
    fecha_expedicion: '2026-11-09',
    renovable: true,
    forma_pago: 'Financiado',
    periodicidad: 'Mensual',
    asesor_id: 1,
    sede: 'Duitama',
    tomador: parte(),
    asegurado: parte(),
    relacion: 'Tomador y asegurado',
    beneficiario: {
      aplica: true,
      nombre: 'Fiduciaria del Llano S.A.',
      documento: '900.410.220-1',
      en_remision: true,
    },
    liquidacion: {
      prima_neta: '12504202.00',
      iva_prima: '2375798.00',
      gastos_expedicion: '38000.00',
      iva_gastos: '7220.00',
      pct_iva: '19.00',
      valor_iva: '2383018.00',
      prima_total: '14880000.00',
      total_pagar: '14925220.00',
      valor_asegurado: '595200000.00',
      pct_comision: '20.00',
      valor_comision: '2500840.00',
      pct_retencion: '11.00',
      valor_retencion: '275092.00',
      pct_retencion_iva: '1.00',
      valor_retencion_iva: '25008.00',
      pct_retencion_ica: '0.97',
      valor_retencion_ica: '24258.00',
      comision_neta: '2176482.00',
    },
    contadores: { anexos: 2, archivos: 0, siniestros: 1 },
    puede_editar: true,
    renovar: { disponible: true, motivo: '' },
    anexos: { disponible: true, motivo: '' },
    poliza_origen: null,
    renovaciones: [],
    ...extra,
  };
}

function Listado() {
  const { search } = useLocation();
  return <div>listado{search}</div>;
}

function montar(ruta: string | { pathname: string; state?: unknown } = '/polizas/7', rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/polizas" element={<Listado />} />
          <Route path="/polizas/:id" element={<PolizaDetailPage />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

const dato = (campo: string) => screen.getByTestId(`poliza-dato-${campo}`);

beforeEach(() => {
  vi.mocked(api.obtenerPoliza).mockReset().mockResolvedValue(detalle());
  vi.mocked(api.actividadDePoliza)
    .mockReset()
    .mockResolvedValue([
      { id: 1, accion: 'crear', resumen: 'Registró la póliza 994-0024-14', usuario: 'Laura Gómez', fecha: new Date().toISOString() },
    ]);
});

describe('HU-013 · detalle de la póliza', () => {
  it('CA-1 · resumen con todos los datos', async () => {
    montar();
    expect(await screen.findByTestId('poliza-numero')).toHaveTextContent('994-0024-14');
    expect(vi.mocked(api.obtenerPoliza).mock.calls[0][0]).toBe(7);
    expect(screen.getByTestId('poliza-estado')).toHaveTextContent('Vigente');
    expect(screen.getByTestId('poliza-dias')).toHaveTextContent('355 días restantes');
    expect(dato('cliente')).toHaveTextContent('Andina Construcciones SAS');
    expect(dato('documento')).toHaveTextContent('800.451.223-2');
    expect(dato('aseguradora')).toHaveTextContent('Berkley International Seguros');
    expect(dato('ramo')).toHaveTextContent('Cumplimiento');
    expect(dato('riesgo')).toHaveTextContent('Contrato 024-2024');
    expect(dato('expedicion')).toHaveTextContent('09 Nov 2026');
    expect(dato('inicio')).toHaveTextContent('17 Nov 2026');
    expect(dato('fin')).toHaveTextContent('17 Nov 2027');
    expect(dato('renovable')).toHaveTextContent('Sí');
    expect(dato('forma-pago')).toHaveTextContent('Financiado');
    expect(dato('periodicidad')).toHaveTextContent('Mensual'); // HU-033
    expect(dato('asesor')).toHaveTextContent('Laura Gómez');
    expect(screen.getByText('NUEVA')).toBeInTheDocument();
  });

  it('CA-1 · datos opcionales vacíos', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ riesgo: '', fecha_expedicion: null, asesor: null, renovable: false, nueva: false, renovacion: true }),
    );
    montar();
    await screen.findByTestId('poliza-numero');
    expect(dato('riesgo')).toHaveTextContent('—');
    expect(dato('expedicion')).toHaveTextContent('—');
    expect(dato('asesor')).toHaveTextContent('Sin asignar');
    expect(dato('renovable')).toHaveTextContent('No');
    expect(screen.getByText('RENOV')).toBeInTheDocument();
  });

  it('CA-2 · valores liquidados con comisión para quien la puede ver', async () => {
    montar();
    const valores = await screen.findByTestId('poliza-valores');
    expect(within(valores).getByTestId('poliza-prima-anual')).toHaveTextContent('$ 14.880.000');
    expect(within(valores).getByTestId('poliza-prima-neta')).toHaveTextContent('$ 12.504.202');
    expect(within(valores).getByTestId('poliza-gastos')).toHaveTextContent('$ 38.000');
    expect(within(valores).getByTestId('poliza-iva')).toHaveTextContent('IVA (19%)$ 2.383.018');
    expect(within(valores).getByTestId('poliza-comision')).toHaveTextContent('Comisión (20%)$ 2.500.840');
    expect(within(valores).getByTestId('poliza-valor-asegurado')).toHaveTextContent('$ 595.200.000');
    expect(within(valores).getByTestId('poliza-total')).toHaveTextContent('$ 14.925.220');
    // HU-015 CA-5: retenciones sumadas y comisión neta.
    expect(within(valores).getByTestId('poliza-retenciones')).toHaveTextContent('$ 324.358');
    expect(within(valores).getByTestId('poliza-comision-neta')).toHaveTextContent('$ 2.176.482');
  });

  it('HU-054 CA-7 · con anexos con prima: prima inicial, anexos y prima total', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({
        anexos_valores: {
          cantidad: 2,
          prima_neta_inicial: '12124202.00',
          prima_neta_anexos: '380000.00',
          prima_total_inicial: '14427800.00',
          prima_total_anexos: '452200.00',
        },
      }),
    );
    montar();
    const valores = await screen.findByTestId('poliza-valores');
    expect(within(valores).getByTestId('poliza-prima-inicial')).toHaveTextContent('Prima inicial$ 12.124.202');
    expect(within(valores).getByTestId('poliza-prima-anexos')).toHaveTextContent('Anexos (+/−)+$ 380.000');
    expect(within(valores).getByTestId('poliza-prima-neta')).toHaveTextContent('Prima total$ 12.504.202');
  });

  it('HU-054 CA-7 · sin anexos con prima sólo la prima neta', async () => {
    montar();
    const valores = await screen.findByTestId('poliza-valores');
    expect(within(valores).getByTestId('poliza-prima-neta')).toHaveTextContent('Prima neta$ 12.504.202');
    expect(within(valores).queryByTestId('poliza-prima-inicial')).not.toBeInTheDocument();
  });

  it('HU-020 RN-2 · sin comisión desde el API la fila no aparece', async () => {
    const base = detalle();
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({
        liquidacion: {
          ...base.liquidacion,
          pct_comision: null,
          valor_comision: null,
          pct_retencion: null,
          valor_retencion: null,
          pct_retencion_iva: null,
          valor_retencion_iva: null,
          pct_retencion_ica: null,
          valor_retencion_ica: null,
          comision_neta: null,
        },
      }),
    );
    montar('/polizas/7', 'Cobros');
    await screen.findByTestId('poliza-valores');
    expect(screen.queryByTestId('poliza-comision')).not.toBeInTheDocument();
    expect(screen.queryByTestId('poliza-retenciones')).not.toBeInTheDocument();
    expect(screen.queryByTestId('poliza-comision-neta')).not.toBeInTheDocument();
    expect(screen.getByTestId('poliza-prima-neta')).toBeInTheDocument();
  });

  it('CA-3 · tomador, asegurado, relación y beneficiario oneroso', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({
        asegurado: parte({ id: 9, nombre: 'Álvaro Salgado Guzmán', tipo_documento: 'C.C.', documento: '19.334.556', tipo_persona: 'Natural' }),
        relacion: 'Laboral',
      }),
    );
    montar();
    await usuario.click(await screen.findByTestId('tab-tomador'));
    expect(dato('tomador-nombre')).toHaveTextContent('Andina Construcciones SAS');
    expect(dato('tomador-documento')).toHaveTextContent('NIT 800.451.223-2');
    expect(dato('relacion')).toHaveTextContent('Laboral');
    expect(dato('asegurado-nombre')).toHaveTextContent('Álvaro Salgado Guzmán');
    expect(dato('asegurado-documento')).toHaveTextContent('C.C. 19.334.556');
    expect(dato('tipo-persona')).toHaveTextContent('Natural');
    expect(screen.getByTestId('beneficiario-nombre')).toHaveTextContent('Fiduciaria del Llano S.A.');
    expect(screen.getByTestId('beneficiario-documento')).toHaveTextContent('900.410.220-1');
    expect(screen.getByTestId('beneficiario-remision')).toHaveTextContent('Sí');
  });

  it('CA-3 · beneficiario exigido pero sin registrar', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ beneficiario: { aplica: true, nombre: '', documento: '', en_remision: false } }),
    );
    montar();
    await usuario.click(await screen.findByTestId('tab-tomador'));
    expect(screen.getByTestId('beneficiario-nombre')).toHaveTextContent('Sin registrar');
    expect(screen.getByTestId('beneficiario-documento')).toHaveTextContent('Sin registrar');
    expect(screen.getByTestId('beneficiario-remision')).toHaveTextContent('No');
  });

  it('CA-4 · "No aplica" cuando el ramo no exige beneficiario oneroso', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ beneficiario: { aplica: false, nombre: '', documento: '', en_remision: false } }),
    );
    montar();
    await usuario.click(await screen.findByTestId('tab-tomador'));
    expect(screen.getByTestId('beneficiario-no-aplica')).toHaveTextContent('No aplica');
    expect(screen.queryByTestId('beneficiario-nombre')).not.toBeInTheDocument();
  });

  it('CA-5 · pestañas con contadores reales, actividad y pestaña activa marcada', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('poliza-numero');
    expect(screen.getByTestId('tab-resumen')).toHaveClass('on');
    expect(screen.getByTestId('tab-anexos')).toHaveTextContent('Anexos2');
    expect(screen.getByTestId('tab-siniestros')).toHaveTextContent('Siniestros1');
    expect(api.actividadDePoliza).not.toHaveBeenCalled();

    await usuario.click(screen.getByTestId('tab-actividad'));
    expect(screen.getByTestId('tab-actividad')).toHaveClass('on');
    expect(screen.getByTestId('tab-resumen')).not.toHaveClass('on');
    expect(await screen.findByTestId('actividad-item')).toHaveTextContent('Registró la póliza 994-0024-14');
    expect(screen.getByTestId('actividad-item')).toHaveTextContent('Laura Gómez');

    // E9: ninguna pestaña queda con el aviso de pendiente.
    await usuario.click(screen.getByTestId('tab-siniestros'));
    expect(screen.getByTestId('tab-siniestros')).toHaveClass('on');
    expect(screen.queryByTestId('pestana-pendiente')).not.toBeInTheDocument();
    expect(screen.queryByTestId('poliza-valores')).not.toBeInTheDocument();
  });

  it('HU-029 CA-4 · la bitácora de cobro sólo para quien tiene `cobros.ver`', async () => {
    montar('/polizas/7', 'Perfil desconocido');
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('tab-cobros')).not.toBeInTheDocument();
  });

  it('HU-029 CA-4 · el asesor comercial ve la pestaña de la bitácora', async () => {
    montar('/polizas/7', 'Asesor comercial');
    await screen.findByTestId('poliza-numero');
    // HU-033: la pestaña pasa a llamarse "Cartera y cobro" (cuotas + bitácora).
    expect(screen.getByTestId('tab-cobros')).toHaveTextContent('Cartera y cobro');
  });

  it('HU-029 CA-5 · `?tab=cobros` (el "Recordar" de la bandeja) abre la bitácora de cobro', async () => {
    montar('/polizas/7?tab=cobros', 'Cobros');
    await screen.findByTestId('poliza-numero');
    expect(screen.getByTestId('tab-cobros')).toHaveClass('on');
    expect(screen.getByTestId('cobros')).toBeInTheDocument();
  });

  it('HU-029 CA-4 · sin `cobros.ver` `?tab=cobros` abre el resumen', async () => {
    montar('/polizas/7?tab=cobros', 'Perfil desconocido');
    await screen.findByTestId('poliza-numero');
    expect(screen.getByTestId('tab-resumen')).toHaveClass('on');
    expect(screen.queryByTestId('cobros')).not.toBeInTheDocument();
  });

  it('una pestaña desconocida en la URL abre el resumen', async () => {
    montar('/polizas/7?tab=otra');
    await screen.findByTestId('poliza-numero');
    expect(screen.getByTestId('tab-resumen')).toHaveClass('on');
  });

  it('CA-5 · actividad vacía y con error', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.actividadDePoliza).mockResolvedValueOnce([]);
    montar();
    await usuario.click(await screen.findByTestId('tab-actividad'));
    expect(await screen.findByText('Sin actividad registrada')).toBeInTheDocument();
  });

  it('CA-5 · actividad con error', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.actividadDePoliza).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falló la actividad' }));
    montar();
    await usuario.click(await screen.findByTestId('tab-actividad'));
    expect(await screen.findByText('Falló la actividad')).toBeInTheDocument();
  });

  it('CA-6 · volver al listado con los filtros que traía', async () => {
    const usuario = userEvent.setup();
    montar({ pathname: '/polizas/7', state: { desde: '?estado=por_vencer' } });
    await usuario.click(await screen.findByTestId('btn-volver-polizas'));
    expect(screen.getByText('listado?estado=por_vencer')).toBeInTheDocument();
  });

  it('CA-6 · abierto directamente vuelve al listado sin filtros', async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-volver-polizas'));
    expect(screen.getByText('listado')).toBeInTheDocument();
  });

  it('CA-7 · póliza inexistente', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerPoliza).mockRejectedValue(new ApiError(404, { codigo: 'no_encontrado', mensaje: 'x' }));
    montar('/polizas/999');
    expect(await screen.findByTestId('poliza-no-encontrada')).toHaveTextContent('Póliza no encontrada');
    await usuario.click(screen.getByTestId('link-volver-polizas'));
    expect(screen.getByText('listado')).toBeInTheDocument();
  });

  it('CA-7 · identificador no numérico no consulta el API', async () => {
    montar('/polizas/PZ001');
    expect(await screen.findByTestId('poliza-no-encontrada')).toBeInTheDocument();
    expect(api.obtenerPoliza).not.toHaveBeenCalled();
  });

  it('error del servidor con reintento', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerPoliza).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falló el servidor' }));
    montar();
    expect(await screen.findByTestId('poliza-error')).toHaveTextContent('Falló el servidor');
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByTestId('poliza-numero')).toBeInTheDocument();
  });

  it('HU-020 CA-2 · Editar y Renovar sólo si puede editar esta póliza', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(detalle({ puede_editar: false }));
    montar('/polizas/7', 'Asesor comercial');
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('btn-editar-poliza')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-renovar-poliza')).not.toBeInTheDocument();
    expect(screen.getByTestId('btn-descargar-poliza')).toBeInTheDocument();
  });

  it('HU-020 CA-2 · con permiso sobre la póliza aparecen Editar y Renovar', async () => {
    montar();
    await waitFor(() => expect(screen.getByTestId('btn-editar-poliza')).toBeInTheDocument());
    expect(screen.getByTestId('btn-renovar-poliza')).toBeInTheDocument();
  });
});

describe('api/polizas · porcentaje', () => {
  it('formatea sin decimales sobrantes', () => {
    expect(api.porcentaje('19.00')).toBe('19%');
    expect(api.porcentaje('15.50')).toBe('15,5%');
  });
});

describe('HU-018 · comisión del vendedor en el detalle', () => {
  it('la tarjeta sólo aparece con comisiones.ver (HU-020 RN-2)', async () => {
    const { unmount } = montar();
    expect(await screen.findByTestId('comision-vendedor')).toBeInTheDocument();
    unmount();

    montar('/polizas/7', 'Asesor comercial');
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('comision-vendedor')).toBeNull();
  });
});


describe('HU-016 · renovar desde el detalle', () => {
  it('CA-1 · "Renovar" abre el asistente en modo renovación', async () => {
    render(
      <ConSesion usuario={usuarioDePrueba('Administrador')}>
        <MemoryRouter initialEntries={['/polizas/7']}>
          <Routes>
            <Route path="/polizas/:id" element={<PolizaDetailPage />} />
            <Route path="/polizas/:id/renovar" element={<div>asistente de renovación</div>} />
          </Routes>
        </MemoryRouter>
      </ConSesion>,
    );

    await userEvent.click(await screen.findByTestId('btn-renovar-poliza'));

    expect(await screen.findByText('asistente de renovación')).toBeInTheDocument();
  });

  it('CA-4 · no renovable: botón deshabilitado y motivo', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ renovar: { disponible: false, motivo: 'La póliza está marcada como no renovable' } }),
    );
    montar();

    expect(await screen.findByTestId('btn-renovar-poliza')).toBeDisabled();
    expect(screen.getByTestId('poliza-no-renovable')).toHaveTextContent('marcada como no renovable');
  });

  it('RN-2 · muestra la cadena de renovaciones con enlaces', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({
        poliza_origen: { id: 3, numero: 'ORIG-1' },
        renovaciones: [{ id: 9, numero: 'REN-2' }],
      }),
    );
    montar();

    expect(await screen.findByTestId('poliza-dato-origen')).toHaveTextContent('ORIG-1');
    expect(within(screen.getByTestId('poliza-dato-renovada-por')).getByRole('link')).toHaveAttribute('href', '/polizas/9');
  });
});


describe('HU-032 · documentos pendientes en el detalle', () => {
  const pendientes = [
    { tipo: 'poliza' as const, etiqueta: 'Póliza' },
    { tipo: 'tarjeta_propiedad' as const, etiqueta: 'Tarjeta de propiedad' },
    { tipo: 'cedula' as const, etiqueta: 'Cédula' },
  ];

  it('avisa qué documentos faltan y lleva a la pestaña Archivos', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ documentos: { exigidos: pendientes, pendientes }, documentos_pendientes: pendientes }),
    );
    montar();

    const aviso = await screen.findByTestId('poliza-documentos-pendientes');
    expect(aviso).toHaveTextContent('Documentos pendientes: Póliza, Tarjeta de propiedad y Cédula');
    expect(screen.getByTestId('btn-ir-archivos')).toHaveTextContent('Cargar en Archivos');
    await userEvent.click(screen.getByTestId('btn-ir-archivos'));

    expect(screen.getByTestId('tab-archivos')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('archivos-tab')).toBeInTheDocument();
    expect(screen.queryByTestId('btn-ir-archivos')).toBeNull();
  });

  it('quien no edita la póliza sólo puede ver los archivos', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ puede_editar: false, documentos: { exigidos: pendientes, pendientes: [pendientes[0]] } }),
    );
    montar();

    expect(await screen.findByTestId('poliza-documentos-pendientes-lista')).toHaveTextContent(/^Póliza$/);
    expect(screen.getByTestId('btn-ir-archivos')).toHaveTextContent('Ver archivos');
  });

  it('sin pendientes no hay aviso', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(detalle({ documentos: { exigidos: pendientes, pendientes: [] } }));
    montar();
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('poliza-documentos-pendientes')).toBeNull();
  });
});

describe('HU-044 · observaciones de la póliza', () => {
  it('se muestran y quien puede editar la póliza las cambia', async () => {
    vi.mocked(api.obtenerPoliza)
      .mockResolvedValueOnce(detalle({ observaciones: 'Factura a nombre de la empresa' }))
      .mockResolvedValue(detalle({ observaciones: 'Renovar con el mismo valor' }));
    vi.mocked(api.editarObservaciones).mockReset().mockResolvedValue(detalle());
    const usuario = userEvent.setup();
    montar();

    expect(await screen.findByTestId('poliza-observaciones-texto')).toHaveTextContent(
      'Factura a nombre de la empresa',
    );
    await usuario.click(screen.getByTestId('btn-editar-observaciones'));
    const campo = screen.getByTestId('campo-observaciones-poliza');
    expect(campo).toHaveValue('Factura a nombre de la empresa');
    await usuario.clear(campo);
    await usuario.type(campo, 'Renovar con el mismo valor');
    await usuario.click(screen.getByTestId('btn-guardar-observaciones'));

    expect(api.editarObservaciones).toHaveBeenCalledWith(7, 'Renovar con el mismo valor');
    await waitFor(() =>
      expect(screen.getByTestId('poliza-observaciones-texto')).toHaveTextContent('Renovar con el mismo valor'),
    );
  });

  it('un error del API se muestra y el texto se conserva', async () => {
    vi.mocked(api.editarObservaciones)
      .mockReset()
      .mockRejectedValue(new ApiError(403, { codigo: 'sin_permiso', mensaje: 'No tienes permiso' }));
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-editar-observaciones'));
    await usuario.type(screen.getByTestId('campo-observaciones-poliza'), 'Nota');
    await usuario.click(screen.getByTestId('btn-guardar-observaciones'));

    expect(await screen.findByTestId('observaciones-error')).toHaveTextContent('No tienes permiso');
    expect(screen.getByTestId('campo-observaciones-poliza')).toHaveValue('Nota');
  });

  it('sin observaciones lo dice, y quien no edita la póliza no ve Editar', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(detalle({ puede_editar: false }));
    montar();

    expect(await screen.findByTestId('poliza-observaciones-texto')).toHaveTextContent('Sin observaciones');
    expect(screen.queryByTestId('btn-editar-observaciones')).toBeNull();
  });
});

describe('HU-045 · cancelar la póliza', () => {
  const MOTIVOS = [
    { id: 3, nombre: 'Vendió el objeto' },
    { id: 4, nombre: 'Falleció asegurado' },
  ];
  const hoy = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  };

  beforeEach(() => {
    vi.mocked(api.motivosDeCancelacion).mockReset().mockResolvedValue(MOTIVOS);
    vi.mocked(api.cancelarPoliza).mockReset().mockResolvedValue(detalle());
    vi.mocked(api.propuestaCancelacion).mockReset().mockResolvedValue({
      dias_vigencia: 365,
      dias_causados: 200,
      dias_no_causados: 165,
      prima_neta_no_causada: '452054.79',
      iva_no_causado: '85890.41',
      total_devolver: '537945.20',
      ajuste_comision: '67808.22',
    });
  });

  it('cancela con fecha, motivo y observación, y muestra el aviso de cancelada', async () => {
    const cancelada = detalle({
      estado: 'Cancelada',
      estado_vigencia: 'Cancelada',
      cancelar: { disponible: false, motivo: 'La póliza ya está cancelada' },
      cancelacion: {
        fecha: '2026-11-30',
        motivo: 'Vendió el objeto',
        observacion: 'El cliente vendió el vehículo',
        usuario: 'Laura Gómez',
        registrada_en: '2026-11-30T15:00:00Z',
        importada: false,
        dias_vigencia: 365,
        dias_no_causados: 165,
        devolucion_sugerida: '537945.20',
        valor_devolucion: '500000.00',
        ajuste_comision: '67808.22',
      },
      reactivar: { disponible: true, motivo: '' },
    });
    vi.mocked(api.obtenerPoliza).mockResolvedValueOnce(detalle()).mockResolvedValue(cancelada);
    const usuario = userEvent.setup();
    montar();

    await usuario.click(await screen.findByTestId('btn-cancelar-poliza'));
    expect(screen.getByTestId('cancelar-fecha')).toHaveValue(hoy());
    expect(screen.getByTestId('cancelar-fecha')).toHaveAttribute('max', hoy());
    expect(screen.getByTestId('cancelar-fecha')).toHaveAttribute('min', '2026-11-17');
    await usuario.click(screen.getByTestId('btn-confirmar-cancelacion'));
    expect(screen.getByTestId('cancelar-motivo-error')).toHaveTextContent('Elige el motivo');
    expect(screen.getByTestId('cancelar-observacion-error')).toBeInTheDocument();
    expect(api.cancelarPoliza).not.toHaveBeenCalled();

    await waitFor(() => expect(screen.getAllByRole('option', { name: 'Vendió el objeto' })).toHaveLength(1));
    await usuario.selectOptions(screen.getByTestId('cancelar-motivo'), '3');
    await usuario.type(screen.getByTestId('cancelar-observacion'), '  El cliente vendió el vehículo ');
    await usuario.click(screen.getByTestId('btn-confirmar-cancelacion'));

    expect(api.cancelarPoliza).toHaveBeenCalledWith(7, {
      fecha: hoy(),
      motivo_id: 3,
      observacion: 'El cliente vendió el vehículo',
      valor_devolucion: null,
      ajuste_comision: null,
    });
    const aviso = await screen.findByTestId('poliza-cancelada');
    expect(aviso).toHaveTextContent('Póliza cancelada el 30 Nov 2026 · Motivo: Vendió el objeto · Por Laura Gómez');
    expect(screen.getByTestId('poliza-cancelada-observacion')).toHaveTextContent('El cliente vendió el vehículo');
    expect(screen.queryByTestId('cancelar-poliza')).toBeNull();
    expect(screen.queryByTestId('btn-cancelar-poliza')).toBeNull();
    expect(screen.getByTestId('poliza-estado')).toHaveTextContent('Cancelada');
  });

  it('una fecha futura o anterior al inicio no se envía', () => {
    const entrada = { fecha: '2026-12-31', motivo_id: 3, observacion: 'x' };
    expect(api.validarCancelacion(entrada, '2026-11-17', '2026-11-30').fecha).toMatch(/no puede ser futura/);
    expect(api.validarCancelacion({ ...entrada, fecha: '2026-11-01' }, '2026-11-17', '2026-11-30').fecha).toMatch(
      /anterior al inicio de la vigencia \(17 Nov 2026\)/,
    );
    expect(api.validarCancelacion({ ...entrada, fecha: '2026-11-29' }, '2026-12-10', '2026-11-30').fecha).toMatch(
      /aún no inicia/,
    );
    expect(api.validarCancelacion({ ...entrada, fecha: '' }, '2026-11-17', '2026-11-30').fecha).toBeDefined();
    expect(api.validarCancelacion({ ...entrada, fecha: '2026-11-17' }, '2026-11-17', '2026-11-30')).toEqual({});
    expect(api.fechaMinimaDeCancelacion('2026-12-10', '2026-11-30')).toBe('2026-11-30');
  });

  it('un error del API se muestra en su campo', async () => {
    vi.mocked(api.cancelarPoliza).mockRejectedValue(
      new ApiError(422, { codigo: 'invalido', mensaje: 'Elige un motivo activo marcado como «Cancelación»', campo: 'motivo_id' }),
    );
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-cancelar-poliza'));
    await waitFor(() => expect(screen.getAllByRole('option', { name: 'Vendió el objeto' })).toHaveLength(1));
    await usuario.selectOptions(screen.getByTestId('cancelar-motivo'), '3');
    await usuario.type(screen.getByTestId('cancelar-observacion'), 'Nota');
    await usuario.click(screen.getByTestId('btn-confirmar-cancelacion'));

    expect(await screen.findByTestId('cancelar-motivo-error')).toHaveTextContent('Elige un motivo activo');
    expect(screen.getByTestId('cancelar-poliza')).toBeInTheDocument();
  });

  it('sin motivos de cancelación lo dice y enlaza a Configuración › Motivos', async () => {
    vi.mocked(api.motivosDeCancelacion).mockResolvedValue([]);
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-cancelar-poliza'));

    expect(await screen.findByTestId('cancelar-sin-motivos')).toHaveTextContent('No hay motivos de cancelación configurados');
    expect(screen.getByTestId('link-configurar-motivos')).toHaveAttribute('href', '/configuracion/motivos');
    expect(screen.getByTestId('btn-confirmar-cancelacion')).toBeDisabled();
    await usuario.click(screen.getByText('Volver'));
    expect(screen.queryByTestId('cancelar-poliza')).toBeNull();
  });

  it('sin permiso o si no está en vigor no se ofrece cancelar', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(detalle({ puede_cancelar: false }));
    const { unmount } = montar();
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('btn-cancelar-poliza')).toBeNull();
    unmount();

    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({ cancelar: { disponible: false, motivo: 'La póliza está vencida: no se puede cancelar' } }),
    );
    montar();
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('btn-cancelar-poliza')).toBeNull();
  });

  it('una cancelada del sistema anterior lo indica sin datos', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(
      detalle({
        estado: 'Cancelada',
        estado_vigencia: 'Cancelada',
        cancelacion: {
          fecha: null,
          motivo: null,
          observacion: '',
          usuario: null,
          registrada_en: null,
          importada: true,
          dias_vigencia: null,
          dias_no_causados: null,
          devolucion_sugerida: null,
          valor_devolucion: null,
          ajuste_comision: null,
        },
      }),
    );
    montar();
    expect(await screen.findByTestId('poliza-cancelada-detalle')).toHaveTextContent('en el sistema anterior');
  });
});

describe('HU-045 · devolución de prima y reactivación', () => {
  const MOTIVOS = [{ id: 3, nombre: 'Vendió el objeto' }];
  const cancelada = () =>
    detalle({
      estado: 'Cancelada',
      estado_vigencia: 'Cancelada',
      cancelar: { disponible: false, motivo: 'La póliza ya está cancelada' },
      reactivar: { disponible: true, motivo: '' },
      cancelacion: {
        fecha: '2026-11-20',
        motivo: 'No pago',
        observacion: 'No pagó la cuota',
        usuario: 'Laura Gómez',
        registrada_en: '2026-11-20T15:00:00Z',
        importada: false,
        dias_vigencia: 365,
        dias_no_causados: 165,
        devolucion_sugerida: '537945.20',
        valor_devolucion: '500000.00',
        ajuste_comision: '67808.22',
      },
    });

  beforeEach(() => {
    vi.mocked(api.motivosDeCancelacion).mockReset().mockResolvedValue(MOTIVOS);
    vi.mocked(api.cancelarPoliza).mockReset().mockResolvedValue(detalle());
    vi.mocked(api.reactivarPoliza).mockReset().mockResolvedValue(detalle());
    vi.mocked(api.propuestaCancelacion).mockReset().mockResolvedValue({
      dias_vigencia: 365,
      dias_causados: 200,
      dias_no_causados: 165,
      prima_neta_no_causada: '452054.79',
      iva_no_causado: '85890.41',
      total_devolver: '537945.20',
      ajuste_comision: '67808.22',
    });
  });

  it('el diálogo muestra la devolución sugerida y envía la editada', async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-cancelar-poliza'));

    expect(await screen.findByTestId('devolucion-dias')).toHaveTextContent('365 · 200 · 165');
    expect(screen.getByTestId('devolucion-prima')).toHaveTextContent('$ 452.055');
    expect(screen.getByTestId('devolucion-iva')).toHaveTextContent('$ 85.890');
    expect(screen.getByTestId('devolucion-total')).toHaveTextContent('$ 537.945');
    expect(screen.getByTestId('devolucion-ajuste-comision')).toHaveTextContent('$ 67.808');
    await usuario.selectOptions(screen.getByTestId('cancelar-motivo'), '3');
    await usuario.type(screen.getByTestId('cancelar-observacion'), 'No pagó');
    await usuario.type(screen.getByTestId('cancelar-valor-devolucion'), '500.000,50');
    await usuario.type(screen.getByTestId('cancelar-ajuste-comision'), '60000');
    await usuario.click(screen.getByTestId('btn-confirmar-cancelacion'));

    expect(api.cancelarPoliza).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ valor_devolucion: '500000.50', ajuste_comision: '60000' }),
    );
  });

  it('sin comisiones.ver no se muestra ni se envía el ajuste de comisión', async () => {
    vi.mocked(api.propuestaCancelacion).mockResolvedValue({
      dias_vigencia: 365,
      dias_causados: 200,
      dias_no_causados: 165,
      prima_neta_no_causada: '452054.79',
      iva_no_causado: '85890.41',
      total_devolver: '537945.20',
      ajuste_comision: null,
    });
    const usuario = userEvent.setup();
    // Un perfil con `polizas.cancelar` pero sin `comisiones.ver` (hoy no existe: se simula).
    montar('/polizas/7', 'Asesor comercial');
    await screen.findByTestId('poliza-numero');
    expect(screen.queryByTestId('btn-cancelar-poliza')).toBeInTheDocument();
    await usuario.click(screen.getByTestId('btn-cancelar-poliza'));
    expect(await screen.findByTestId('devolucion-total')).toBeInTheDocument();
    expect(screen.queryByTestId('cancelar-ajuste-comision')).toBeNull();
    expect(screen.queryByTestId('devolucion-ajuste-comision')).toBeNull();
  });

  it('el aviso de cancelada muestra la devolución y el ajuste; reactivar la vuelve a vigente', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValueOnce(cancelada()).mockResolvedValue(detalle());
    const usuario = userEvent.setup();
    montar();

    expect(await screen.findByTestId('poliza-cancelada-devolucion')).toHaveTextContent('$ 500.000');
    expect(screen.getByTestId('poliza-cancelada-ajuste')).toHaveTextContent('$ 67.808');
    expect(screen.queryByTestId('btn-cancelar-poliza')).toBeNull();
    await usuario.click(screen.getByTestId('btn-reactivar-poliza'));
    expect(screen.getByTestId('reactivar-fecha')).toHaveAttribute('min', '2026-11-20');
    await usuario.click(screen.getByTestId('btn-confirmar-reactivacion'));
    expect(screen.getByTestId('reactivar-observacion-error')).toBeInTheDocument();
    expect(api.reactivarPoliza).not.toHaveBeenCalled();
    await usuario.type(screen.getByTestId('reactivar-observacion'), ' El cliente pagó ');
    await usuario.click(screen.getByTestId('btn-confirmar-reactivacion'));

    expect(api.reactivarPoliza).toHaveBeenCalledWith(7, { fecha: expect.any(String), observacion: 'El cliente pagó' });
    await waitFor(() => expect(screen.queryByTestId('poliza-cancelada')).toBeNull());
    expect(screen.queryByTestId('reactivar-poliza')).toBeNull();
  });

  it('un error del API al reactivar se muestra', async () => {
    vi.mocked(api.obtenerPoliza).mockResolvedValue(cancelada());
    vi.mocked(api.reactivarPoliza).mockRejectedValue(
      new ApiError(422, { codigo: 'x', mensaje: 'La fecha de reactivación no puede ser futura', campo: 'fecha' }),
    );
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-reactivar-poliza'));
    await usuario.type(screen.getByTestId('reactivar-observacion'), 'Pagó');
    await usuario.click(screen.getByTestId('btn-confirmar-reactivacion'));
    expect(await screen.findByTestId('reactivar-fecha-error')).toHaveTextContent('no puede ser futura');
  });
});
