/**
 * HU-038 — Tablero renovado.
 *
 * Un `test()` por cada `#### Scenario` de las specs `tablero-indicadores` y `bandeja-atencion`
 * (cambio `hu-038-tablero-renovado`). Los escenarios de cobro de «Para hoy» están en
 * `hu-029-bitacora-cobro.spec.ts` y `hu-033-cuotas-cartera.spec.ts`.
 *
 * Cada prueba usa un asesor nuevo con una cartera controlada (el asesor sólo ve sus pólizas), así
 * los valores del tablero son exactos aunque otras pruebas registren pólizas. Datos sintéticos.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { masDias } from '../apoyo/expediente';
import { enLaBaseDePruebas } from '../apoyo/sesion';
import {
  carteraDe,
  crearAsesorEnBase,
  crearTecnicoEnBase,
  diasAlInicioDelMesAnterior,
  entrarCon,
  resumenPorApi,
} from '../apoyo/tablero';

const PRIMA = 1_190_000;

async function tablero(page: Page, asesor: string) {
  await entrarCon(page, asesor);
  await expect(page.getByTestId('para-hoy')).toBeVisible();
}

test.describe('Requirement · Indicadores calculados', () => {
  test('@regresion Apertura de /dashboard', async ({ page }, testInfo) => {
    const asesor = crearAsesorEnBase();
    // Expedida hace 40 días: nunca cae en el mes en curso.
    carteraDe(asesor, [{ prefijo: 'VIG', inicio: -10, expedicion: -40, fin: 355 }]);
    await tablero(page, asesor);
    await expect(page.getByTestId('kpi-vigentes-valor')).toHaveText('1');
    await expect(page.getByTestId('kpi-primas-valor')).toHaveText('$0M');

    // Una póliza vigente expedida hoy suma una vigente y su prima a las del mes.
    carteraDe(asesor, [{ prefijo: 'HOY', inicio: 0, expedicion: 0, fin: 365 }]);
    await page.reload();
    await expect(page.getByTestId('kpi-vigentes-valor')).toHaveText('2');
    await expect(page.getByTestId('kpi-primas-valor')).toHaveText('$1,2M');
    await expect(page.getByTestId('kpi-primas')).toContainText('1 póliza');
    await page.screenshot({ path: testInfo.outputPath('hu-038-tablero.png'), fullPage: true });
  });

  test('Reglas de cada indicador', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [
      { prefijo: 'VIG', inicio: -10, expedicion: -40, fin: 355 },
      { prefijo: 'HOY', fin: 0 }, // renovable que vence hoy: cuenta en renovaciones
      { prefijo: 'VEN', fin: -5 },
      { prefijo: 'CAN', inicio: 0, expedicion: 0, fin: 365, estado: 'Cancelada' },
      { prefijo: 'REN', fin: 20, estado: 'Renovada' },
    ]);
    await entrarCon(page, asesor);
    const { indicadores } = await resumenPorApi(page);
    expect(indicadores.polizas_vigentes.valor).toBe(2);
    expect(indicadores.primas_mes.polizas).toBe(0); // la cancelada no suma primas
    expect(indicadores.renovaciones.polizas).toBe(1);
    expect(indicadores.renovaciones.vencidas_sin_renovar).toBe(1);
    // Cuotas Únicas (vencen 30 días después del inicio): la de VIG está al día; las de HOY, VEN
    // y REN (una renovada aún debe su prima) están vencidas; la cancelada no se cobra.
    expect(indicadores.cartera).toEqual({
      saldo: `${4 * PRIMA}.00`,
      vencido: `${3 * PRIMA}.00`,
      cuotas_vencidas: 3,
    });
    await expect(page.getByTestId('kpi-cartera-nota')).toHaveText('$3,6M vencido (75%)');
  });

  test('Indicadores según permisos', async ({ page }) => {
    // HU-049: el Técnico ve la cartera (`cobros.ver`) pero no las comisiones (`comisiones.ver`).
    await entrarCon(page, crearTecnicoEnBase());
    await expect(page.getByTestId('kpi-vigentes')).toBeVisible();
    await expect(page.getByTestId('kpi-cartera')).toBeVisible();
    await expect(page.getByTestId('kpi-comisiones')).toHaveCount(0);
    const { indicadores, cartera } = await resumenPorApi(page);
    expect(indicadores.comisiones_mes).toBeNull();
    expect(indicadores.cartera).not.toBeNull();
    expect(cartera).not.toBeNull();

    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    await expect(page.getByTestId('kpi-comisiones')).toBeVisible();
    await expect(page.getByTestId('kpi-cartera')).toBeVisible();
  });
});

test.describe('Requirement · Comparación mensual', () => {
  test('@regresion Existe información del mes anterior', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    const mesAnterior = diasAlInicioDelMesAnterior();
    carteraDe(asesor, [
      // Vigente al cierre del mes anterior y hoy.
      { prefijo: 'VIEJA', inicio: -120, fin: 245 },
      // Expedida el día 1 del mes anterior: base del mismo periodo.
      { prefijo: 'ANT', inicio: mesAnterior, expedicion: mesAnterior, fin: mesAnterior + 365 },
      // Dos expedidas hoy.
      { prefijo: 'HOY1', inicio: 0, expedicion: 0, fin: 365 },
      { prefijo: 'HOY2', inicio: 0, expedicion: 0, fin: 365 },
    ]);
    await tablero(page, asesor);
    await expect(page.getByTestId('kpi-vigentes-nota')).toHaveText(/^▲ 100% vs cierre de \w+$/);
    await expect(page.getByTestId('kpi-vigentes-nota')).toHaveClass(/\bup\b/);
    await expect(page.getByTestId('kpi-primas-nota')).toHaveText(/^▲ 100% vs 1–\d+ \w+$/);
  });
});

test.describe('Requirement · Sin historia suficiente', () => {
  test('No hay datos del mes anterior', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'NUEVA', inicio: 0, expedicion: 0, fin: 365 }]);
    await tablero(page, asesor);
    await expect(page.getByTestId('kpi-vigentes-valor')).toHaveText('1');
    await expect(page.getByTestId('kpi-vigentes-nota')).toHaveCount(0);
    await expect(page.getByTestId('kpi-primas-nota')).toHaveCount(0);
  });
});

test.describe('Requirement · Formato de valores monetarios', () => {
  test('Indicador en millones con valor exacto', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'MIL', inicio: 0, expedicion: 0, fin: 365 }]);
    await tablero(page, asesor);
    const primas = page.getByTestId('kpi-primas-valor');
    await expect(primas).toHaveText('$1,2M');
    await expect(primas).toHaveAttribute('title', '$ 1.190.000');
  });
});

test.describe('Requirement · Alcance por rol', () => {
  test('@regresion Asesor comercial frente a administrador', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'PROPIA', inicio: 0, expedicion: 0, fin: 20 }]);
    carteraDe('laura.gomez@amerseguros.com', [{ prefijo: 'AJENA', inicio: 0, expedicion: 0, fin: 20 }]);

    await tablero(page, asesor);
    await expect(page.getByTestId('tablero-alcance')).toContainText('sólo tus pólizas');
    const propio = await resumenPorApi(page);
    expect(propio.alcance).toBe('propia');
    expect(propio.indicadores.polizas_vigentes.valor).toBe(1);
    expect(propio.produccion.serie.at(-1)?.polizas).toBe(1);
    expect(propio.composicion.vendedores).toBeNull();
    await expect(page.getByTestId('composicion-vendedores')).toHaveCount(0);

    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    const agencia = await resumenPorApi(page);
    expect(agencia.alcance).toBe('agencia');
    expect(agencia.indicadores.polizas_vigentes.valor).toBeGreaterThanOrEqual(2);
    expect(agencia.produccion.serie.at(-1)!.polizas).toBeGreaterThanOrEqual(2);
    await expect(page.getByTestId('composicion-vendedores')).toBeVisible();
  });
});

test.describe('Requirement · Accesibilidad del gráfico', () => {
  test('Lectura del valor de cada barra', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'ACC', inicio: 0, expedicion: 0, fin: 365 }]);
    await tablero(page, asesor);
    const actual = page.locator('[data-testid^="prod-mes-"].hoy');
    // El asesor no ve comisiones: el nombre accesible sólo trae las primas.
    await expect(actual).toHaveAccessibleName(/^\w+ \d{4}: \$ 1\.190\.000 en primas, 1 póliza$/);
    await actual.focus();
    await expect(actual).toHaveAttribute('aria-pressed', 'true');
  });
});

test.describe('Requirement · Producción de los últimos doce meses', () => {
  test('@regresion Apertura del tablero', async ({ page }, testInfo) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'PROD', inicio: 0, expedicion: 0, fin: 365 }]);
    await tablero(page, asesor);
    const columnas = page.locator('[data-testid^="prod-mes-"]');
    await expect(columnas).toHaveCount(12);
    await expect(columnas.last()).toHaveClass(/\bhoy\b/);
    await expect(page.getByTestId('produccion-lectura')).toContainText('(en curso)');
    await expect(page.getByTestId('produccion-lectura')).toContainText('$1,2M en primas');
    await page.getByTestId('produccion').screenshot({ path: testInfo.outputPath('hu-038-produccion.png') });
  });

  test('Mes con cero producción', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'UNO', inicio: 0, expedicion: 0, fin: 365 }]);
    await tablero(page, asesor);
    const columnas = page.locator('[data-testid^="prod-mes-"]');
    await expect(columnas.last().locator('.tb-b.pri')).toHaveAttribute('style', /height: \d+%/);
    await expect(columnas.first().locator('.tb-b.pri')).toHaveAttribute('style', /height: 0%/);
    await columnas.first().hover();
    await expect(page.getByTestId('produccion-lectura')).toContainText('$0M en primas');
  });
});

test.describe('Requirement · Renovaciones próximas y resultado', () => {
  test('@regresion Ventanas de renovación', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [
      { prefijo: 'R10', fin: 10 },
      { prefijo: 'R45', fin: 45 },
      { prefijo: 'R80', fin: 80 },
      { prefijo: 'NOREN', fin: 10, renovable: false },
    ]);
    await tablero(page, asesor);
    const ventanas = page.getByTestId('renovacion-ventana');
    await expect(ventanas).toHaveCount(3);
    for (const [i, rango] of ['0–30 días', '31–60 días', '61–90 días'].entries()) {
      await expect(ventanas.nth(i)).toContainText(rango);
      await expect(ventanas.nth(i)).toContainText('1 póliza · $1,2M');
    }
  });

  test('Resultado de los últimos 90 días', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [
      { prefijo: 'RENOVADA', fin: -20, estado: 'Renovada' },
      { prefijo: 'SINREN', fin: -1 },
      { prefijo: 'NOREN', fin: -30, renovable: false },
    ]);
    await tablero(page, asesor);
    await expect(page.getByTestId('renovaciones-porcentaje')).toHaveText('33,3 % renovado');
    await expect(page.getByTestId('resultado-renovadas')).toHaveText('1 renovadas');
    await expect(page.getByTestId('resultado-sin-renovar')).toHaveText('1 sin renovar');
    await expect(page.getByTestId('resultado-no-renovables')).toHaveText('1 no renovables');
  });
});

test.describe('Requirement · Cartera por edades', () => {
  test('@regresion Cuotas en cada tramo', async ({ page }, testInfo) => {
    const asesor = crearAsesorEnBase();
    // Cuota Única a 30 días del inicio: vence mañana y hace 10, 45 y 90 días.
    carteraDe(asesor, [
      { prefijo: 'MAN', inicio: -29, fin: 336 },
      { prefijo: 'D10', inicio: -40, fin: 325 },
      { prefijo: 'D45', inicio: -75, fin: 290 },
      { prefijo: 'D90', inicio: -120, fin: 245 },
    ]);
    await tablero(page, asesor);
    for (const tramo of ['al_dia', 'd1_30', 'd31_60', 'd60']) {
      await expect(page.getByTestId(`tramo-${tramo}`)).toContainText('1 cuota');
      await expect(page.getByTestId(`tramo-${tramo}`)).toContainText('$1,2M');
    }
    await expect(page.getByTestId('kpi-cartera-valor')).toHaveText('$4,8M');
    await page.getByTestId('cartera').screenshot({ path: testInfo.outputPath('hu-038-cartera.png') });
    await page.getByTestId('cartera-ver').click();
    await expect(page).toHaveURL(/\/cobros$/);
  });
});

test.describe('Requirement · Composición de la cartera vigente', () => {
  test('@regresion Aseguradoras de mayor prima', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    // Siete aseguradoras: la primera con tres pólizas, la segunda con dos, las demás con una.
    const reparto = [0, 0, 0, 1, 1, 2, 3, 4, 5, 6];
    carteraDe(
      asesor,
      reparto.map((aseguradora) => ({ prefijo: 'ASG', inicio: -10, fin: 355, aseguradora })),
    );
    await tablero(page, asesor);
    const nombres = page.getByTestId('grupo-nombre');
    await expect(nombres).toHaveCount(6);
    await expect(nombres.last()).toHaveText('Otros (2)');
    await expect(page.getByTestId('grupo-valores').first()).toContainText('30%');
    const { composicion } = await resumenPorApi(page);
    const total = composicion.aseguradoras.reduce((suma, g) => suma + g.porcentaje, 0);
    expect(Math.round(total)).toBe(100);
  });
});

test.describe('Requirement · Tablero sin datos', () => {
  test('@regresion Base de datos nueva', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    await tablero(page, asesor);
    await expect(page.getByTestId('kpi-vigentes-valor')).toHaveText('0');
    await expect(page.getByTestId('kpi-vigentes-nota')).toHaveCount(0);
    await expect(page.getByTestId('produccion-vacia')).toHaveText('Aún no hay producción registrada');
    await expect(page.getByTestId('renovaciones-vacia')).toHaveText('Sin renovaciones en los próximos 90 días');
    await expect(page.getByTestId('cartera-vacia')).toHaveText('No hay saldo por cobrar');
    await expect(page.getByTestId('composicion-vacia')).toHaveText('Sin pólizas vigentes');
    await expect(page.getByTestId('para-hoy-vacio')).toHaveText('No tienes pendientes por ahora');
  });
});

test.describe('Requirement · Tablero compacto', () => {
  test('@regresion Pantalla de portátil y teléfono', async ({ page }, testInfo) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [
      { prefijo: 'C1', inicio: 0, expedicion: 0, fin: 20 },
      { prefijo: 'C2', fin: -3 },
      { prefijo: 'C3', inicio: -40, fin: 325, aseguradora: 1 },
    ]);
    const medidas = () =>
      page.evaluate(() => {
        const c = document.querySelector('.content') as HTMLElement;
        return { sobraAncho: c.scrollWidth - c.clientWidth, sobraAlto: c.scrollHeight - c.clientHeight, alto: c.clientHeight };
      });
    for (const [ancho, alto] of [
      [1920, 1080],
      [1366, 768],
      [390, 844],
    ]) {
      await page.setViewportSize({ width: ancho, height: alto });
      if (ancho === 1920) await tablero(page, asesor);
      else await page.reload();
      await expect(page.getByTestId('composicion')).toBeVisible();
      const m = await medidas();
      expect(m.sobraAncho, `sin barra horizontal a ${ancho}px`).toBeLessThanOrEqual(0);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(ancho);
      if (ancho === 1920) expect(m.sobraAlto, 'todo a la vista a 1920×1080').toBeLessThanOrEqual(0);
      if (ancho === 1366) expect(m.sobraAlto, 'a 1366×768, menos de media pantalla').toBeLessThan(m.alto / 2);
      await page.screenshot({ path: testInfo.outputPath(`hu-038-${ancho}x${alto}.png`) });
    }
  });
});

// --- bandeja-atencion: «Para hoy» --------------------------------------------------------------

test.describe('Requirement · Composición de la bandeja', () => {
  test('@regresion Apertura del tablero con pendientes', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [
      { prefijo: 'PV20', fin: 20 },
      { prefijo: 'VEN3', fin: -3 },
      { prefijo: 'PV0', fin: 0 },
      { prefijo: 'VEN40', fin: -40 },
      { prefijo: 'VIG', inicio: -10, fin: 120 },
    ]);
    await tablero(page, asesor);
    await expect(page.getByTestId('hoy-vencidas-valor')).toHaveText('2');
    await expect(page.getByTestId('hoy-por-vencer-valor')).toHaveText('2');
    // Conteos, no listas de pólizas; el asesor no recibe las cuotas vencidas.
    await expect(page.getByTestId('para-hoy')).not.toContainText('VEN40');
    await expect(page.getByTestId('hoy-cuotas')).toHaveCount(0);
  });

  test('Más de diez pendientes', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'UNA', fin: 5 }]);
    await tablero(page, asesor);
    const altoConUna = (await page.getByTestId('para-hoy').boundingBox())!.height;

    carteraDe(
      asesor,
      Array.from({ length: 11 }, (_, i) => ({ prefijo: `PV${i}`, fin: i + 1 })),
    );
    await page.reload();
    await expect(page.getByTestId('hoy-por-vencer-valor')).toHaveText('12');
    expect((await page.getByTestId('para-hoy').boundingBox())!.height).toBe(altoConUna);
  });

  test('Más de tres compromisos de cobro', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    const polizas = carteraDe(
      asesor,
      Array.from({ length: 5 }, (_, i) => ({ prefijo: `COMP${i}`, inicio: -5, fin: 360 })),
    );
    await entrarComo(page, 'cobros');
    for (const p of polizas) {
      const { estado } = await llamarApi(page, 'POST', `/polizas/${p.id}/cobros`, {
        canal: 'llamada',
        resultado: 'volver_a_llamar',
        observacion: 'Pide que lo llamen hoy',
        proximo_contacto: masDias(0),
      });
      expect(estado).toBe(201);
    }
    await page.context().clearCookies();
    await tablero(page, asesor);
    await expect(page.getByTestId('hoy-compromisos-valor')).toHaveText('5');
    await expect(page.getByTestId('hoy-compromiso')).toHaveCount(3);
    await expect(page.getByTestId('hoy-compromisos')).toContainText('y 2 más');
  });
});

test.describe('Requirement · Semáforo por urgencia', () => {
  test('Elemento vencido, por vencer y de renovación', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [
      { prefijo: 'VEN', fin: -2 },
      { prefijo: 'PV', fin: 9 },
    ]);
    await tablero(page, asesor);
    await expect(page.getByTestId('hoy-vencidas').locator('.tb-punto')).toHaveAttribute('style', /var\(--red\)/);
    await expect(page.getByTestId('hoy-por-vencer').locator('.tb-punto')).toHaveAttribute('style', /var\(--amb\)/);
  });
});

test.describe('Requirement · Acción directa', () => {
  test('@regresion Del conteo al listado filtrado', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'PV', fin: 6 }]);
    await tablero(page, asesor);
    await page.getByTestId('hoy-por-vencer').click();
    await expect(page).toHaveURL(/\/polizas\?estado=por_vencer$/);
    await expect(page.getByTestId('chip-por_vencer')).toHaveClass(/\bon\b/);
  });

  test('"Renovar" sobre un elemento', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    const [poliza] = carteraDe(asesor, [
      { prefijo: 'REN', fin: 12 },
      { prefijo: 'OTRA', fin: 14 },
    ]);
    await tablero(page, asesor);
    await expect(page.getByTestId('hoy-por-vencer-valor')).toHaveText('2');
    enLaBaseDePruebas(
      `from apps.polizas.models import Poliza; Poliza.objects.filter(pk=${poliza.id}).update(estado="Renovada")`,
    );
    await page.reload();
    await expect(page.getByTestId('hoy-por-vencer-valor')).toHaveText('1');
  });
});

test.describe('Requirement · Bandeja vacía', () => {
  test('@regresion No hay pendientes', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'VIG', inicio: -10, fin: 200 }]);
    await tablero(page, asesor);
    await expect(page.getByTestId('para-hoy-vacio')).toHaveText('No tienes pendientes por ahora');
    await expect(page.getByTestId('hoy-vencidas')).toHaveCount(0);
  });
});

test.describe('Requirement · Alcance por rol (Para hoy)', () => {
  test('@regresion Asesor frente a administrador', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    carteraDe(asesor, [{ prefijo: 'PROPIA', fin: 5 }]);
    carteraDe('laura.gomez@amerseguros.com', [{ prefijo: 'AJENA', fin: 4 }]);
    await tablero(page, asesor);
    await expect(page.getByTestId('hoy-por-vencer-valor')).toHaveText('1');

    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    const { para_hoy } = await resumenPorApi(page);
    expect(para_hoy.por_vencer).toBeGreaterThanOrEqual(2);
  });
});
