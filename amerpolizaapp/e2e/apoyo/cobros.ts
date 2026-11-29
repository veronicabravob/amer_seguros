/** Utilidades de las pruebas E2E de cartera y cobros (HU-033). Datos sintéticos. */

import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, type Page } from '@playwright/test';
import { abrirPestana } from './expediente';
import { enLaBaseDePruebas } from './sesion';
import { clienteDeLaSemilla } from './tablero';

const API = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'api');

export type PolizaConPlan = {
  numero: string;
  periodicidad?: 'Unica' | 'Anual' | 'Semestral' | 'Trimestral' | 'Bimestral' | 'Mensual' | '';
  /** Total a pagar en pesos (por omisión 1.200.000). */
  total?: number;
  /** Días respecto a hoy. */
  inicio?: number;
  fin?: number;
  correoAsesor?: string;
  aseguradoraId?: number;
  clienteId?: number;
  /** `false`: sin pasar por `registrar_alta` (póliza anterior a HU-033, sin cuotas). */
  conPlan?: boolean;
};

/**
 * Registra una póliza con su periodicidad y su plan de cuotas en la base E2E (por
 * `registrar_alta`, como la emisión). Devuelve su id.
 */
export function polizaConPlan(p: PolizaConPlan): number {
  const aseguradora =
    p.aseguradoraId !== undefined ? `Aseguradora.objects.get(pk=${p.aseguradoraId})` : 'Aseguradora.objects.get(nit="860.026.182-5")';
  const total = p.total ?? 1_200_000;
  const alta = p.conPlan === false ? 'poliza.save()' : 'registrar_alta(asesor, poliza)';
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
        'poliza = Poliza(',
        `    numero="${p.numero}", aseguradora=${aseguradora},`,
        '    ramo=Ramo.objects.get(subramo="Vehículos livianos"),',
        `    cliente=Cliente.objects.get(pk=${p.clienteId ?? clienteDeLaSemilla()}),`,
        '    sede=Sede.objects.get(nombre="Duitama"), asesor=asesor,',
        `    fecha_inicio=hoy + timedelta(days=${p.inicio ?? 0}),`,
        `    fecha_fin=hoy + timedelta(days=${p.fin ?? 365}), estado="Vigente",`,
        `    periodicidad="${p.periodicidad ?? 'Mensual'}", riesgo="Riesgo E2E",`,
        `    prima_neta=Decimal("${total}"), prima_total=Decimal("${total}"), total_pagar=Decimal("${total}"),`,
        ')',
        alta,
        'print(poliza.pk)',
      ].join('\n'),
    ),
  );
}

/** Abre la pestaña "Cartera y cobro" de la póliza y espera la tabla de cuotas o su vacío. */
export async function abrirCartera(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'cobros');
  await expect(page.getByTestId('cartera')).toBeVisible();
}

/** Corre un comando de Django contra la base E2E con variables de entorno extra. */
export function comandoE2E(args: string[], env: Record<string, string> = {}): string {
  return execFileSync('uv', ['run', 'python', 'manage.py', ...args], {
    cwd: API,
    encoding: 'utf-8',
    // UTF-8: en Windows la consola de Python usa otra página de códigos y dañaría las tildes.
    env: { ...process.env, AMER_DB: 'e2e', PYTHONIOENCODING: 'utf-8', ...env },
  });
}

/** "1.234.567" de un texto como "$ 1.234.567". */
export const numero = (texto: string | null) => Number((texto ?? '').replace(/[^\d]/g, ''));

/** `dd/mm/aaaa` de hoy + `dias` (el formato de la cartera). */
export function fechaCartera(dias: number): string {
  const fecha = new Date();
  fecha.setDate(fecha.getDate() + dias);
  const dd = String(fecha.getDate()).padStart(2, '0');
  const mm = String(fecha.getMonth() + 1).padStart(2, '0');
  return `${dd}/${mm}/${fecha.getFullYear()}`;
}
