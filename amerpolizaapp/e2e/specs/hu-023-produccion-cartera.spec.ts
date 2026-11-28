/**
 * HU-023 — Producción mensual y cartera por ramo.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-023-produccion-cartera/specs/tablero-indicadores/spec.md`.
 *
 * Con asesores nuevos (cartera vacía) los valores son exactos; la administradora se contrasta con
 * el API.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { crearAsesorEnBase, entrarCon, polizaDe } from '../apoyo/tablero';
import { enLaBaseDePruebas } from '../apoyo/sesion';

type Mes = { mes: string; etiqueta: string; nuevas: number; actual: boolean };

/** Los últimos `n` meses, del más antiguo al actual, como `AAAA-MM` (hora de Colombia). */
function ultimosMeses(n: number): string[] {
  const hoy = new Date(new Date().toLocaleString('en-US', { timeZone: 'America/Bogota' }));
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(hoy.getFullYear(), hoy.getMonth() - (n - 1 - i), 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
  });
}

/** Días desde hoy hasta el día 15 del mes que está `atras` meses antes (≤ 0). */
function diasAlDia15(atras: number): number {
  return Number(
    enLaBaseDePruebas(
      'from apps.polizas.services import hoy;' +
        'from apps.tablero.services import inicio_de_mes;' +
        `d = inicio_de_mes(hoy(), ${atras}).replace(day=15);` +
        'print(min((d - hoy()).days, 0))',
    ),
  );
}

async function serieDelApi(page: Page): Promise<Mes[]> {
  const { estado, cuerpo } = await llamarApi<{ serie: Mes[] }>(page, 'GET', '/dashboard/produccion?meses=6');
  expect(estado).toBe(200);
  return cuerpo.serie;
}

test.describe('Requirement · Producción de los últimos seis meses', () => {
  test('@regresion CA-1 · apertura del tablero', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const serie = await serieDelApi(page);
    const meses = ultimosMeses(6);
    expect(serie.map((m) => m.mes)).toEqual(meses);

    for (const m of serie) {
      const columna = page.getByTestId(`prod-mes-${m.mes}`);
      await expect(columna).toHaveAttribute('data-valor', String(m.nuevas));
      if (m.actual) await expect(columna).toHaveClass(/\bon\b/);
      else await expect(columna).not.toHaveClass(/\bon\b/);
    }
    await expect(page.getByTestId('produccion-mes-actual')).toHaveText(String(serie[5].nuevas));
    await page.screenshot({ path: testInfo.outputPath('hu-023-ca1-produccion.png'), fullPage: true });
  });
});

test.describe('Requirement · Mes sin producción', () => {
  test('@regresion CA-4 · mes con cero pólizas nuevas', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    // Dos pólizas este mes y una hace dos meses; el resto de meses, sin producción.
    polizaDe(asesor, { inicio: 0, fin: 365, expedicion: 0 });
    polizaDe(asesor, { inicio: 0, fin: 300, expedicion: 0 });
    const hace2 = diasAlDia15(2);
    polizaDe(asesor, { inicio: hace2, fin: hace2 + 365, expedicion: hace2 });

    await entrarCon(page, asesor);
    const meses = ultimosMeses(6);
    const valores = [0, 0, 0, 1, 0, 2];
    for (const [i, m] of meses.entries()) {
      await expect(page.getByTestId(`prod-mes-${m}`)).toHaveAttribute('data-valor', String(valores[i]));
    }
    const altura = (m: string) =>
      page.getByTestId(`prod-mes-${m}`).locator('.prodbar').evaluate((e) => (e as HTMLElement).style.height);
    expect(await altura(meses[5])).toBe('100%');
    expect(await altura(meses[3])).toBe('50%');
    expect(await altura(meses[4])).toBe('0%');
  });
});

test.describe('Requirement · Accesibilidad del gráfico', () => {
  test('CA-5 · lectura del valor de cada barra', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const serie = await serieDelApi(page);
    const barras = page.getByTestId('produccion').getByRole('img');
    await expect(barras).toHaveCount(6);
    const actual = serie[5];
    const texto = actual.nuevas === 1 ? '1 póliza nueva' : `${actual.nuevas} pólizas nuevas`;
    await expect(page.getByRole('img', { name: `${actual.etiqueta} ${actual.mes.slice(0, 4)}: ${texto}` })).toBeVisible();
  });
});

test.describe('Requirement · Cartera por ramo ordenada', () => {
  test('@regresion CA-2 · ramos con prima acumulada', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const { cuerpo } = await llamarApi<{ ramo: string; polizas: number; prima: string; comision: string | null }[]>(
      page,
      'GET',
      '/dashboard/cartera-ramo',
    );
    expect(cuerpo.length).toBeGreaterThan(1);
    const primas = cuerpo.map((r) => Number(r.prima));
    expect([...primas].sort((a, b) => b - a)).toEqual(primas);

    const filas = page.getByTestId('ramo-fila');
    await expect(filas).toHaveCount(cuerpo.length);
    for (const [i, r] of cuerpo.entries()) {
      await expect(filas.nth(i).getByTestId('ramo-nombre')).toHaveText(r.ramo);
      const valor = '$ ' + new Intl.NumberFormat('es-CO').format(Math.round(Number(r.prima)));
      await expect(filas.nth(i).getByTestId('ramo-valores')).toContainText(valor);
      await expect(filas.nth(i).getByTestId('ramo-valores')).toContainText('comisión');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-023-ca2-cartera.png'), fullPage: true });

    // El asesor no ve la comisión.
    const asesor = crearAsesorEnBase();
    polizaDe(asesor, { inicio: -10, fin: 300 });
    await page.context().clearCookies();
    await entrarCon(page, asesor);
    await expect(page.getByTestId('ramo-fila')).toHaveCount(1);
    await expect(page.getByTestId('ramo-valores')).toHaveText('1 póliza · $ 1.190.000');
  });
});

test.describe('Requirement · Proporción de las barras', () => {
  test('CA-3 · ramo con la mayor prima', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const { cuerpo } = await llamarApi<{ prima: string; porcentaje: number }[]>(page, 'GET', '/dashboard/cartera-ramo');
    const barras = page.getByTestId('ramo-barra');
    await expect(barras.first()).toHaveAttribute('style', /width: 100%/);
    const mayor = Number(cuerpo[0].prima);
    for (const [i, r] of cuerpo.entries()) {
      expect(r.porcentaje).toBe(Math.round((Number(r.prima) * 100) / mayor));
      await expect(barras.nth(i)).toHaveAttribute('style', new RegExp(`width: ${r.porcentaje}%`));
    }
  });
});
