/**
 * HU-016 — Renovar póliza.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-016-renovar-poliza/specs/renovacion-polizas/spec.md` y
 * del escenario añadido en `specs/polizas/spec.md` (sincronizados en `openspec/specs/`).
 *
 * Cada prueba emite por el API su propia póliza "Por vencer" con la configuración de la 994-0024-14
 * de la semilla (Berkley · Cumplimiento), así no depende del orden ni toca las sembradas.
 */

import { expect, test, type Page } from '@playwright/test';
import { crearAseguradoraPorApi, entrarComo, llamarApi, nombreUnico } from '../apoyo/catalogos';
import { crearClientePorApi, idDePoliza, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';

type Detalle = {
  id: number;
  numero: string;
  fecha_fin: string;
  estado: string;
  renovacion: boolean;
  renovar: { disponible: boolean; motivo: string };
  liquidacion: { pct_comision: string | null; valor_comision: string | null };
};

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const masDias = (dias: number, desde = new Date()) => {
  const d = new Date(desde);
  d.setDate(d.getDate() + dias);
  return iso(d);
};

/**
 * Emite por el API una póliza que vence en 10 días (Por vencer), con la sesión de la página.
 * HU-049: emite el Técnico, que no tiene vendedor propio: se asigna el de Carlos Rincón.
 */
async function emitirPorVencer(page: Page, extra: Record<string, unknown> = {}) {
  const origen = await idDePoliza(page, '994-0024-14');
  const { cuerpo: config } = await llamarApi<{ ramo_id: number; aseguradora_id: number }>(page, 'GET', `/polizas/${origen}`);
  const { cuerpo: vendedores } = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/polizas/vendedores');
  const vendedor = vendedores.find((v) => v.nombre === 'Carlos Rincón') ?? vendedores[0];
  const { estado, cuerpo } = await llamarApi<Detalle>(page, 'POST', '/polizas', {
    vendedor_id: vendedor.id,
    numero: numeroUnico('ORIG'),
    cliente_id: await crearClientePorApi(page),
    aseguradora_id: config.aseguradora_id,
    ramo_id: config.ramo_id,
    fecha_inicio: masDias(-355),
    fecha_expedicion: masDias(-355), // HU-051: obligatoria
    fecha_fin: masDias(10),
    riesgo: 'Contrato a renovar',
    prima_neta: '1000000',
    ...extra,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

/** Renueva por el API con la propuesta y un número nuevo. */
async function renovarPorApi(page: Page, id: number, extra: Record<string, unknown> = {}) {
  const { cuerpo: propuesta } = await llamarApi<{ datos: Record<string, unknown> }>(page, 'GET', `/polizas/${id}/renovacion`);
  const { cliente_nombre: _nombre, ...datos } = propuesta.datos;
  return llamarApi<Detalle>(page, 'POST', `/polizas/${id}/renovar`, { ...datos, numero: numeroUnico('REN'), fecha_expedicion: masDias(0), ...extra });
}

test.describe('Requirement · Renovación con datos heredados', () => {
  test('@regresion CA-1 · acción "Renovar" sobre una póliza vigente', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const origen = await emitirPorVencer(page);
    await page.goto(`/polizas/${origen.id}`);

    await page.getByTestId('btn-renovar-poliza').click();

    await expect(page).toHaveURL(new RegExp(`/polizas/${origen.id}/renovar$`));
    await expect(page.getByTestId('renovacion-origen')).toContainText(origen.numero);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
    await expect(page.getByTestId('campo-aseguradora_id')).toHaveValue(/\d+/);
    await expect(page.getByTestId('campo-ramo_id')).toHaveValue(/\d+/);
    await expect(page.getByTestId('campo-numero')).toHaveValue('');
    await page.screenshot({ path: testInfo.outputPath('hu-016-ca1-precargado.png'), fullPage: true });
    await page.getByTestId('paso-2').click();
    await expect(page.getByTestId('campo-fecha_inicio')).toHaveValue(masDias(1, new Date(`${origen.fecha_fin}T12:00:00`)));
    await expect(page.getByTestId('campo-riesgo')).toHaveValue('Contrato a renovar');
    await page.getByTestId('paso-4').click();
    await expect(page.getByTestId('campo-vendedor_id')).toContainText('Carlos Rincón');
  });
});

test.describe('Requirement · Marca y enlace de renovación', () => {
  test('@regresion CA-2 · confirmación de la renovación', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const origen = await emitirPorVencer(page);
    await page.goto(`/polizas/${origen.id}/renovar`);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
    const numero = numeroUnico('REN');

    await page.getByTestId('campo-numero').fill(numero);
    await page.getByTestId('paso-4').click();
    await page.getByTestId('campo-fecha_expedicion').fill(masDias(0)); // HU-051: obligatoria
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page.getByTestId('poliza-numero')).toHaveText(numero);
    await expect(page).not.toHaveURL(new RegExp(`/polizas/${origen.id}$`));
    await expect(page.locator('.det-title').getByText('RENOV')).toBeVisible();
    await expect(page.getByTestId('poliza-dato-origen')).toHaveText(origen.numero);
    await page.screenshot({ path: testInfo.outputPath('hu-016-ca2-renovada.png'), fullPage: true });
  });
});

test.describe('Requirement · Cierre de la póliza anterior', () => {
  test('@regresion CA-3 · emisión de la renovación', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const origen = await emitirPorVencer(page);
    const { estado, cuerpo: nueva } = await renovarPorApi(page, origen.id);
    expect(estado).toBe(201);

    await page.goto(`/polizas/${origen.id}`);

    await expect(page.getByTestId('poliza-dato-renovada-por')).toHaveText(nueva.numero);
    await expect(page.getByTestId('btn-renovar-poliza')).toBeDisabled();
    await expect(page.getByTestId('poliza-no-renovable')).toContainText('ya fue renovada');
    const { cuerpo } = await llamarApi<Detalle>(page, 'GET', `/polizas/${origen.id}`);
    expect(cuerpo.estado).toBe('Renovada');
    // Sale del chip "Por vencer" (sólo cuenta las Vigentes).
    const { cuerpo: porVencer } = await llamarApi<{ resultados: { id: number }[] }>(page, 'GET', '/polizas?estado=por_vencer&tam=100');
    expect(porVencer.resultados.map((p) => p.id)).not.toContain(origen.id);
    await page.screenshot({ path: testInfo.outputPath('hu-016-ca3-cerrada.png'), fullPage: true });
  });
});

test.describe('Requirement · Póliza no renovable', () => {
  test('@regresion CA-4 · marca de no renovable o motivo registrado', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const noRenovable = await emitirPorVencer(page, { renovable: false });
    const conMotivo = await emitirPorVencer(page);
    enLaBaseDePruebas(
      [
        'from apps.parametros.models import MotivoPoliza',
        'from apps.polizas.models import Poliza',
        'm, _ = MotivoPoliza.objects.get_or_create(nombre="Cliente no renueva E2E", defaults={"no_renovacion": True})',
        `Poliza.objects.filter(pk=${conMotivo.id}).update(motivo_no_renovacion=m)`,
        'print("ok")',
      ].join('\n'),
    );

    await page.goto(`/polizas/${noRenovable.id}`);
    await expect(page.getByTestId('btn-renovar-poliza')).toBeDisabled();
    await expect(page.getByTestId('poliza-no-renovable')).toContainText('marcada como no renovable');
    await page.screenshot({ path: testInfo.outputPath('hu-016-ca4-no-renovable.png'), fullPage: true });

    await page.goto(`/polizas/${conMotivo.id}`);
    await expect(page.getByTestId('btn-renovar-poliza')).toBeDisabled();
    await expect(page.getByTestId('poliza-no-renovable')).toContainText('Cliente no renueva E2E');

    // El API también la rechaza.
    const { estado, cuerpo } = await renovarPorApi(page, conMotivo.id);
    expect(estado).toBe(409);
    expect((cuerpo as unknown as { codigo: string }).codigo).toBe('no_renovable');
  });
});

test.describe('Requirement · Ajuste de prima al renovar', () => {
  test('@regresion CA-5 · cambio de prima con recálculo', async ({ page }) => {
    await entrarComo(page);
    const aseguradora = await crearAseguradoraPorApi(page);
    const subramo = nombreUnico('Renovación');
    const ramo = (comision: string) => ({
      ramo_principal: 'Manejo',
      subramo,
      calcular_iva_gastos: false,
      aplica_iva: true,
      mostrar_mapa_oportunidad: true,
      comisiones: [{ aseguradora_id: aseguradora.id, pct: comision, gastos_defecto: '0' }],
    });
    const creado = await llamarApi<{ id: number }>(page, 'POST', '/ramos', ramo('20'));
    expect(creado.estado).toBe(201);
    const origen = await emitirPorVencer(page, { aseguradora_id: aseguradora.id, ramo_id: creado.cuerpo.id });
    expect(origen.liquidacion.pct_comision).toBe('20.00');

    // El ramo cambia su comisión después de emitir la póliza original.
    expect((await llamarApi(page, 'PUT', `/ramos/${creado.cuerpo.id}`, ramo('35'))).estado).toBe(200);
    const { estado, cuerpo: nueva } = await renovarPorApi(page, origen.id, { prima_neta: '2000000' });

    expect(estado).toBe(201);
    expect(nueva.liquidacion.pct_comision).toBe('35.00');
    expect(Number(nueva.liquidacion.valor_comision)).toBe(700_000);
  });
});

test.describe('Requirement · Cadena de renovaciones en el detalle', () => {
  test('@regresion RN-2 · póliza renovada y su renovación', async ({ page }) => {
    await entrarComo(page);
    const origen = await emitirPorVencer(page);
    const { cuerpo: nueva } = await renovarPorApi(page, origen.id);

    await page.goto(`/polizas/${origen.id}`);
    await page.getByTestId('poliza-dato-renovada-por').getByRole('link').click();

    await expect(page.getByTestId('poliza-numero')).toHaveText(nueva.numero);
    await expect(page.getByTestId('poliza-dato-origen')).toHaveText(origen.numero);
  });
});
