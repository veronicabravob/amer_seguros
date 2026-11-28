/**
 * HU-021 — Indicadores del tablero.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-021-kpis/specs/tablero-indicadores/spec.md`.
 *
 * Los valores exactos se comprueban con asesores creados para cada prueba: su cartera empieza
 * vacía (HU-021 CA-4: el asesor sólo ve sus pólizas), así que otras pruebas de la corrida no
 * cambian los números. La administradora se contrasta con el API.
 */

import { expect, test } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { crearAsesorEnBase, entrarCon, fmt, kpisPorApi, polizaDe } from '../apoyo/tablero';

const PRIMA = 1_190_000; // prima anual de las pólizas de `polizaDe`

test.describe('Requirement · Indicadores calculados', () => {
  test('@regresion CA-1 · apertura de /dashboard', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const antes = await kpisPorApi(page);

    await expect(page.getByTestId('kpi-activas-valor')).toHaveText(
      new Intl.NumberFormat('es-CO').format(antes.polizas_activas.valor),
    );
    await expect(page.getByTestId('kpi-por-vencer-valor')).toHaveText(String(antes.por_vencer.valor));
    await expect(page.getByTestId('kpi-renovaciones-valor')).toHaveText(
      String(antes.renovaciones_abiertas.valor),
    );
    await expect(page.getByTestId('kpi-prima-valor')).toHaveAttribute(
      'title',
      fmt(Number(antes.prima_cartera.valor)),
    );
    // Ya no son los números fijos del prototipo.
    await expect(page.getByTestId('kpi-activas-valor')).not.toHaveText('685');

    // Una póliza vigente nueva se refleja al volver al tablero.
    polizaDe('laura.gomez@amerseguros.com', { inicio: -10, fin: 300 });
    await page.reload();
    await expect(page.getByTestId('kpi-activas-valor')).toHaveText(
      new Intl.NumberFormat('es-CO').format(antes.polizas_activas.valor + 1),
    );
    await expect(page.getByTestId('kpi-prima-valor')).toHaveAttribute(
      'title',
      fmt(Number(antes.prima_cartera.valor) + PRIMA),
    );
    await page.screenshot({ path: testInfo.outputPath('hu-021-ca1-indicadores.png'), fullPage: true });
  });

  test('CA-1 · reglas de cada indicador', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    polizaDe(asesor, { inicio: -100, fin: 200 }); // vigente
    polizaDe(asesor, { inicio: -365, fin: 0 }); // vence hoy: por vencer y renovación abierta
    polizaDe(asesor, { inicio: -365, fin: -5 }); // vencida: renovación abierta vencida
    polizaDe(asesor, { inicio: -100, fin: 100, estado: 'Cancelada' });
    polizaDe(asesor, { inicio: -350, fin: 15, estado: 'Renovada' });
    polizaDe(asesor, { inicio: -400, fin: -31 }); // vencida hace 31 días: ya no es abierta

    await entrarCon(page, asesor);
    await expect(page.getByTestId('kpi-activas-valor')).toHaveText('2');
    await expect(page.getByTestId('kpi-por-vencer-valor')).toHaveText('1');
    await expect(page.getByTestId('kpi-renovaciones-valor')).toHaveText('2');
    await expect(page.getByTestId('kpi-prima-valor')).toHaveAttribute('title', fmt(2 * PRIMA));
  });
});

test.describe('Requirement · Comparación mensual', () => {
  test('@regresion CA-2 · existe información del mes anterior', async ({ page }, testInfo) => {
    // Al alza: una póliza activa desde antes del corte y otra expedida hoy.
    const alza = crearAsesorEnBase();
    polizaDe(alza, { inicio: -400, fin: 300 });
    polizaDe(alza, { inicio: 0, fin: 365, expedicion: 0 });
    await entrarCon(page, alza);
    const subida = page.getByTestId('kpi-activas-variacion');
    await expect(subida).toHaveText('▲ 100% vs mes anterior');
    await expect(subida).toHaveClass(/\bup\b/);
    await expect(page.getByTestId('kpi-prima-variacion')).toHaveText('▲ 100% vs mes anterior');
    await page.screenshot({ path: testInfo.outputPath('hu-021-ca2-alza.png') });

    // A la baja: una de las dos pólizas activas en el corte venció ayer.
    const baja = crearAsesorEnBase();
    polizaDe(baja, { inicio: -400, fin: 300 });
    polizaDe(baja, { inicio: -400, fin: -1 });
    await page.context().clearCookies();
    await entrarCon(page, baja);
    const caida = page.getByTestId('kpi-activas-variacion');
    await expect(caida).toHaveText('▼ 50% vs mes anterior');
    await expect(caida).toHaveClass(/\bdn\b/);
  });
});

test.describe('Requirement · Sin historia suficiente', () => {
  test('@regresion CA-3 · no hay datos del mes anterior', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    polizaDe(asesor, { inicio: 0, fin: 365, expedicion: 0 });
    polizaDe(asesor, { inicio: 1, fin: 200, expedicion: 0 });

    await entrarCon(page, asesor);
    await expect(page.getByTestId('kpi-activas-valor')).toHaveText('2');
    await expect(page.getByTestId('kpis')).not.toContainText('%');
    for (const clave of ['activas', 'prima', 'por-vencer', 'renovaciones']) {
      await expect(page.getByTestId(`kpi-${clave}-variacion`)).toHaveCount(0);
    }
  });
});

test.describe('Requirement · Alcance por rol', () => {
  test('@regresion CA-4 · asesor comercial frente a administrador', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    polizaDe(asesor, { inicio: -20, fin: 300 });

    await entrarCon(page, asesor);
    await expect(page.getByTestId('kpi-activas-valor')).toHaveText('1');
    expect((await kpisPorApi(page)).alcance).toBe('propia');

    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    const agencia = await kpisPorApi(page);
    expect(agencia.alcance).toBe('agencia');
    expect(agencia.polizas_activas.valor).toBeGreaterThan(1);
    await expect(page.getByTestId('kpi-activas-valor')).toHaveText(
      new Intl.NumberFormat('es-CO').format(agencia.polizas_activas.valor),
    );
  });
});

test.describe('Requirement · Formato de valores monetarios', () => {
  test('@regresion CA-5 · indicador en millones con valor exacto', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    polizaDe(asesor, { inicio: -20, fin: 300 });
    polizaDe(asesor, { inicio: -20, fin: 250 });

    await entrarCon(page, asesor);
    const prima = page.getByTestId('kpi-prima-valor');
    await expect(prima).toHaveText('$2,4M');
    await expect(prima).toHaveAttribute('title', '$ 2.380.000');

    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    await expect(page.getByTestId('kpi-prima-valor')).toHaveText(/^\$[\d.]+(,\d)?M$/);
  });
});
