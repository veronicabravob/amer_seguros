/** Utilidades de las pruebas E2E de pólizas (HU-012, HU-013, HU-003). */

import { expect, type Page } from '@playwright/test';
import { llamarApi } from './catalogos';
import { cedulaNueva, sufijo } from './clientes';
import { enLaBaseDePruebas } from './sesion';

export type PolizaFilaApi = {
  id: number;
  numero: string;
  cliente: string;
  documento: string;
  aseguradora: string;
  aseguradora_id: number;
  ramo: string;
  ramo_id: number;
  estado_vigencia: string;
  etiqueta_dias: string;
  avance: number;
  nueva: boolean;
  renovacion: boolean;
  fecha_fin: string;
};

export type PaginaPolizasApi = {
  resultados: PolizaFilaApi[];
  total: number;
  total_agencia: number;
  conteos: Record<string, number>;
  aseguradoras: { id: number; nombre: string }[];
  ramos: { id: number; nombre: string }[];
};

/** `GET /api/polizas?…` con la sesión de la página. */
export async function listarPolizasPorApi(page: Page, query = ''): Promise<PaginaPolizasApi> {
  const { estado, cuerpo } = await llamarApi<PaginaPolizasApi>(page, 'GET', `/polizas${query}`);
  expect(estado).toBe(200);
  return cuerpo;
}

/** Id de una póliza visible por su número exacto. */
export async function idDePoliza(page: Page, numero: string): Promise<number> {
  const pagina = await listarPolizasPorApi(page, `?q=${encodeURIComponent(numero)}`);
  const poliza = pagina.resultados.find((p) => p.numero === numero);
  expect(poliza, `la póliza ${numero} debería estar visible`).toBeDefined();
  return poliza!.id;
}

export type PolizaNueva = {
  numero: string;
  /** Id del cliente tomador. */
  clienteId: number;
  /** Días respecto a hoy. */
  inicio?: number;
  fin?: number;
  /** NIT de la aseguradora (por defecto Allianz, de la semilla). */
  nitAseguradora?: string;
  /** Id del ramo (por defecto Autos · Vehículos livianos, de la semilla). */
  ramoId?: number;
  /** Id de una aseguradora (en lugar del NIT). */
  aseguradoraId?: number;
  sede?: string;
  correoAsesor?: string;
  estado?: 'Vigente' | 'Cancelada' | 'Renovada';
  expedicion?: number;
};

/**
 * Registra una póliza directamente en la base E2E (todavía no hay pantalla de alta: HU-014) y
 * devuelve su id. Pasa por `services.registrar_alta`, así que aplica las mismas reglas.
 */
export function crearPolizaEnBase(p: PolizaNueva): number {
  const aseguradora =
    p.aseguradoraId !== undefined
      ? `Aseguradora.objects.get(pk=${p.aseguradoraId})`
      : `Aseguradora.objects.get(nit="${p.nitAseguradora ?? '860.026.182-5'}")`;
  const ramo =
    p.ramoId !== undefined
      ? `Ramo.objects.get(pk=${p.ramoId})`
      : 'Ramo.objects.get(subramo="Vehículos livianos")';
  const expedicion =
    p.expedicion === undefined ? 'None' : `hoy + timedelta(days=${p.expedicion})`;
  return Number(
    enLaBaseDePruebas(
      [
        'from datetime import timedelta',
        'from decimal import Decimal',
        'from django.utils import timezone',
        'from apps.catalogos.models import Aseguradora, Ramo',
        'from apps.clientes.models import Cliente',
        'from apps.polizas.models import Poliza',
        'from apps.polizas.services import registrar_alta',
        'from apps.sedes.models import Sede',
        'from apps.usuarios.models import Usuario',
        'hoy = timezone.localdate()',
        `asesor = Usuario.objects.get(correo="${p.correoAsesor ?? 'laura.gomez@amerseguros.com'}")`,
        `sede = Sede.objects.get(nombre="${p.sede ?? 'Duitama'}")`,
        'poliza = Poliza(',
        `    numero="${p.numero}", aseguradora=${aseguradora}, ramo=${ramo},`,
        `    cliente=Cliente.objects.get(pk=${p.clienteId}), sede=sede, asesor=asesor,`,
        `    fecha_inicio=hoy + timedelta(days=${p.inicio ?? -30}),`,
        `    fecha_fin=hoy + timedelta(days=${p.fin ?? 200}),`,
        `    fecha_expedicion=${expedicion}, estado="${p.estado ?? 'Vigente'}",`,
        '    riesgo="Riesgo E2E", prima_neta=Decimal("1000000"), valor_iva=Decimal("190000"),',
        '    prima_total=Decimal("1190000"), total_pagar=Decimal("1190000"),',
        '    pct_iva=Decimal("19"), pct_comision=Decimal("15"), valor_comision=Decimal("150000"),',
        ')',
        'registrar_alta(asesor, poliza)',
        'print(poliza.pk)',
      ].join('\n'),
    ),
  );
}

/** Un número de póliza que no choca con otras pruebas de la misma corrida. */
export const numeroUnico = (prefijo = 'E2E') =>
  `${prefijo}-${Date.now().toString(36).toUpperCase()}${Math.floor(Math.random() * 1e4)}`;

/** Crea un cliente propio por el API (la página debe tener sesión de un rol que cree clientes). */
export async function crearClientePorApi(page: Page): Promise<number> {
  const { estado, cuerpo } = await llamarApi<{ id: number }>(page, 'POST', '/clientes', {
    tipo: 'Persona',
    documento: cedulaNueva(),
    nombres: 'Tomador',
    apellidos: `E2E ${sufijo()}`,
    telefono: '+57 311 000 0099',
  });
  expect(estado).toBe(201);
  return cuerpo.id;
}
