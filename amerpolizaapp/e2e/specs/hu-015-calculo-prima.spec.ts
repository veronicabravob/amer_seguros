/**
 * HU-015 — Cálculo de prima, IVA y comisión.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-015-calculo-prima/specs/liquidacion-polizas/spec.md`
 * y del requirement "IVA aplicable a la prima" de `specs/ramos/spec.md`.
 *
 * Se apoya en la semilla: 994-0024-14 (Berkley · Cumplimiento, prima anual $ 14.880.000 con IVA
 * incluido, 15 % de comisión, gastos $ 45.000 con IVA, Berkley con 19 % de IVA, 11 % de retención,
 * 15 % de ReteIVA —sobre el IVA de la comisión— y 0,97 % de ICA) y VID-2210-33 (Previsora · Vida Grupo, ramo exento de IVA).
 * El paso 3 del asistente se verifica en `hu-014-crear-poliza.spec.ts` (CA-6).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi, nombreUnico } from '../apoyo/catalogos';
import { crearClientePorApi, idDePoliza, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';

type Liquidacion = Record<string, string | boolean | null>;

/** "$ 14.880.000" → 14880000 */
const pesosDe = (texto: string | null) => Number((texto ?? '').replace(/[^\d]/g, ''));
const n = (valor: unknown) => Number(valor);

/** Ramo y aseguradora de una póliza de la semilla, por su número. */
async function configDe(page: Page, numero: string) {
  const id = await idDePoliza(page, numero);
  const { cuerpo } = await llamarApi<{ ramo_id: number; aseguradora_id: number }>(page, 'GET', `/polizas/${id}`);
  return { id, ramo_id: cuerpo.ramo_id, aseguradora_id: cuerpo.aseguradora_id };
}

async function liquidar(page: Page, entrada: Record<string, unknown>) {
  return llamarApi<Liquidacion>(page, 'POST', '/polizas/liquidar', entrada);
}

test.describe('Requirement · Descomposición de la prima', () => {
  test('@regresion CA-1 · prima total con IVA incluido', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    const { estado, cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '14880000', modo: 'total' });

    expect(estado).toBe(200);
    expect(n(cuerpo.prima_neta)).toBe(12_504_202);
    expect(n(cuerpo.iva_prima)).toBe(2_375_798);
    expect(n(cuerpo.prima_neta) + n(cuerpo.iva_prima)).toBe(n(cuerpo.prima_total));
    expect(n(cuerpo.prima_total)).toBe(14_880_000);
  });

  test('@regresion CA-1 · prima neta capturada', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    const { cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '1000000' });

    expect(n(cuerpo.iva_prima)).toBe(190_000);
    expect(n(cuerpo.prima_total)).toBe(1_190_000);
  });

  test('@regresion RN-2 · redondeo al peso', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    // 50 × 19 % = 9,5 → 10 (0,5 sube).
    const { cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '50' });

    expect(n(cuerpo.iva_prima)).toBe(10);
    expect(n(cuerpo.prima_neta) + n(cuerpo.iva_prima)).toBe(n(cuerpo.prima_total));
  });
});

test.describe('Requirement · Ramo sin IVA', () => {
  test('@regresion CA-2 · IVA no aplicable', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, 'VID-2210-33');

    const { cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '18600000', modo: 'total', pct_iva: '19' });

    expect(cuerpo.aplica_iva).toBe(false);
    expect(n(cuerpo.valor_iva)).toBe(0);
    expect(n(cuerpo.prima_neta)).toBe(n(cuerpo.prima_total));
  });

  test('@regresion Ramos · el administrador desactiva "Aplica IVA a la prima"', async ({ page }, testInfo) => {
    await entrarComo(page);
    const subramo = nombreUnico('Exento E2E');
    await page.goto('/configuracion/ramos/nuevo');
    await page.getByTestId('campo-ramo_principal').selectOption('Vida');
    await page.getByTestId('campo-subramo').fill(subramo);
    await page.getByTestId('switch-aplica-iva').getByRole('switch').click();
    await expect(page.getByTestId('switch-aplica-iva').getByRole('switch')).toHaveAttribute('aria-checked', 'false');
    await page.screenshot({ path: testInfo.outputPath('hu-015-ramo-sin-iva.png'), fullPage: true });
    const [guardado] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === '/api/ramos' && r.request().method() === 'POST'),
      page.getByTestId('btn-guardar-ramo').click(),
    ]);
    expect(guardado.status()).toBe(201);
    const ramo = (await guardado.json()) as { id: number; aplica_iva: boolean };

    const { cuerpo: detalle } = await llamarApi<{ aplica_iva: boolean }>(page, 'GET', `/ramos/${ramo.id}`);
    expect(detalle.aplica_iva).toBe(false);
    const { aseguradora_id } = await configDe(page, '994-0024-14');
    const { cuerpo } = await liquidar(page, { ramo_id: ramo.id, aseguradora_id, prima: '1000000' });
    expect(n(cuerpo.valor_iva)).toBe(0);
  });
});

test.describe('Requirement · Comisión según ramo y aseguradora', () => {
  test('@regresion CA-3 · porcentaje del ramo para la aseguradora', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    // Berkley paga 15 % en Cumplimiento; la administradora lo ajusta a 20 % (HU-014 RN-4).
    const propuesta = (await liquidar(page, { ramo_id, aseguradora_id, prima: '1000000' })).cuerpo;
    expect(n(propuesta.pct_comision)).toBe(15);
    expect(n(propuesta.valor_comision)).toBe(150_000);
    const { cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '1000000', pct_comision: '20' });
    expect(n(cuerpo.valor_comision)).toBe(200_000);
    expect(cuerpo.base_comision).toBe('prima_neta');
  });

  test('@regresion CA-3 · usuario sin permiso de comisiones', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const { ramo_id, aseguradora_id } = await configDe(page, '100-0575-31');

    const { estado, cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '1000000', pct_comision: '99' });

    expect(estado).toBe(200);
    for (const campo of ['pct_comision', 'valor_comision', 'valor_retencion', 'valor_retencion_iva', 'valor_retencion_ica', 'comision_neta']) {
      expect(cuerpo[campo], campo).toBeNull();
    }
  });
});

test.describe('Requirement · Gastos de expedición con IVA', () => {
  test('@regresion CA-4 · marca activa en el ramo', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    const { cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '1000000' });

    expect(cuerpo.calcular_iva_gastos).toBe(true);
    expect(n(cuerpo.gastos_expedicion)).toBe(45_000);
    expect(n(cuerpo.iva_gastos)).toBe(8_550);
    expect(n(cuerpo.total_pagar)).toBe(1_000_000 + 45_000 + 190_000 + 8_550);
  });
});

test.describe('Requirement · Retenciones de la aseguradora', () => {
  // Scenario "Agencia no responsable de IVA": depende de AGENCIA_RESPONSABLE_IVA, que se fija al
  // arrancar el API; lo verifican las unitarias (test_liquidacion.py, test_liquidar_api.py).
  test('@regresion CA-5 · retenciones combinadas', async ({ page }, testInfo) => {
    await entrarComo(page);
    const { id, ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    const { cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima: '1000000', pct_comision: '20' });
    expect([n(cuerpo.valor_retencion), n(cuerpo.valor_retencion_iva), n(cuerpo.valor_retencion_ica)]).toEqual([22_000, 5_700, 1_940]);
    // ReteIVA sobre el IVA de la comisión: 200.000 × 19 % × 15 % = 5.700.
    expect(n(cuerpo.comision_neta)).toBe(170_360);

    // La tarjeta del detalle muestra las retenciones y la comisión neta guardadas.
    await page.goto(`/polizas/${id}`);
    const valor = async (testId: string) => pesosDe(await page.getByTestId(testId).locator('.v').textContent());
    const comision = await valor('poliza-comision');
    const retenciones = await valor('poliza-retenciones');
    expect(retenciones).toBeGreaterThan(0);
    expect(await valor('poliza-comision-neta')).toBe(comision - retenciones);
    await page.screenshot({ path: testInfo.outputPath('hu-015-ca5-retenciones.png'), fullPage: true });
  });
});

test.describe('Requirement · Formato de moneda', () => {
  test('@regresion CA-6 · presentación de un valor', async ({ page }, testInfo) => {
    await entrarComo(page);
    await page.goto(`/polizas/${await idDePoliza(page, '994-0024-14')}`);

    await expect(page.getByTestId('poliza-prima-anual')).toHaveText('$ 14.880.000');
    await expect(page.getByTestId('poliza-prima-neta').locator('.v')).toHaveText('$ 12.504.202');
    for (const testId of ['poliza-gastos', 'poliza-iva', 'poliza-total', 'poliza-valor-asegurado']) {
      await expect(page.getByTestId(testId).locator('.v')).toHaveText(/^\$ \d{1,3}(\.\d{3})*$/);
    }
    await page.screenshot({ path: testInfo.outputPath('hu-015-ca6-moneda.png'), fullPage: true });
  });
});

test.describe('Requirement · Prima no válida', () => {
  test('@regresion CA-7 · prima cero o negativa', async ({ page }) => {
    await entrarComo(page);
    const { ramo_id, aseguradora_id } = await configDe(page, '994-0024-14');

    for (const prima of ['0', '-1000']) {
      const { estado, cuerpo } = await liquidar(page, { ramo_id, aseguradora_id, prima });
      expect(estado).toBe(422);
      expect(cuerpo.campo).toBe('prima');
      expect(cuerpo.mensaje).toBe('La prima debe ser mayor que cero');
    }
  });
});

test.describe('Requirement · Liquidación congelada', () => {
  test('@regresion RN-3 · cambio posterior del porcentaje del ramo', async ({ page }, testInfo) => {
    await entrarComo(page);
    const clienteId = await crearClientePorApi(page);
    const subramo = nombreUnico('Congelado E2E');
    const numero = numeroUnico('LIQ');
    // Póliza registrada con 20 % de comisión de Allianz para un ramo propio de la prueba.
    const [polizaId, ramoId, aseguradoraId] = enLaBaseDePruebas(
      [
        'from datetime import timedelta',
        'from decimal import Decimal as D',
        'from django.utils import timezone',
        'from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo, RamoPrincipal',
        'from apps.clientes.models import Cliente',
        'from apps.polizas.liquidacion import liquidar_para',
        'from apps.polizas.models import Poliza',
        'from apps.polizas.services import registrar_alta',
        'from apps.usuarios.models import Usuario',
        'hoy = timezone.localdate()',
        'a = Aseguradora.objects.get(nit="860.026.182-5")',
        'manejo = RamoPrincipal.objects.get(nombre="Manejo")',
        `r = Ramo.objects.create(ramo_principal=manejo, subramo="${subramo}")`,
        'ComisionRamo.objects.create(ramo=r, aseguradora=a, pct=D("20"), gastos_defecto=D("0"))',
        'u = Usuario.objects.get(correo="laura.gomez@amerseguros.com")',
        'liq = liquidar_para(r, a, D("1000000"))',
        `p = Poliza(numero="${numero}", aseguradora=a, ramo=r, cliente=Cliente.objects.get(pk=${clienteId}),`,
        '    sede=u.sede, asesor=u, fecha_inicio=hoy, fecha_fin=hoy + timedelta(days=365), **liq.campos_poliza())',
        'registrar_alta(u, p)',
        'print(f"{p.pk},{r.pk},{a.pk}")',
      ].join('\n'),
    )
      .split(',')
      .map(Number);

    const { estado } = await llamarApi(page, 'PUT', `/ramos/${ramoId}`, {
      ramo_principal: 'Manejo',
      subramo,
      calcular_iva_gastos: false,
      aplica_iva: true,
      mostrar_mapa_oportunidad: true,
      comisiones: [{ aseguradora_id: aseguradoraId, pct: '35', gastos_defecto: '0' }],
    });
    expect(estado).toBe(200);

    await page.goto(`/polizas/${polizaId}`);
    await expect(page.getByTestId('poliza-comision')).toHaveText('Comisión (20%)$ 200.000');
    await page.screenshot({ path: testInfo.outputPath('hu-015-rn3-congelada.png'), fullPage: true });
  });
});
