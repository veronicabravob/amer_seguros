/**
 * HU-045 — Cancelar una póliza vigente con motivo y observación.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-30-hu-045-cancelar-poliza/specs/` (sincronizados en
 * `openspec/specs/`): `cancelacion-polizas`, el chip «Canceladas» de `polizas` y el permiso de
 * `control-acceso`, y el cambio `hu-044-045-respuestas-amer` (devolución a prorrata y reactivación).
 * HU-049: cancelan el Administrador, Cobros y el Técnico; el asesor comercial no. El «Ejemplo de
 * AMER» (365 días cancelada a los 200) es un cálculo puro y lo cubre pytest.
 *
 * Usa la semilla: motivos «Vendió el objeto», «Falleció asegurado» y «Cambio de asesor» marcados
 * «Cancelación» y la 994-0024-14 (Berkley · Cumplimiento). Cada prueba cancela pólizas propias.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirPestana, emitirPolizaPropia, masDias } from '../apoyo/expediente';
import { crearClientePorApi, crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';

type Motivo = { id: number; nombre: string; activo: boolean };
type Detalle = {
  id: number;
  numero: string;
  estado: string;
  cancelar: { disponible: boolean; motivo: string };
  cancelacion: { motivo: string | null; observacion: string; usuario: string | null } | null;
};

async function motivosDeCancelacion(page: Page): Promise<Motivo[]> {
  const { estado, cuerpo } = await llamarApi<Motivo[]>(page, 'GET', '/parametros/motivos?accion=cancelacion&activo=true');
  expect(estado).toBe(200);
  return cuerpo;
}

async function cancelarPorApi(page: Page, id: number, extra: Record<string, unknown> = {}) {
  const [motivo] = await motivosDeCancelacion(page);
  return llamarApi<Detalle & { campo?: string; codigo?: string }>(page, 'POST', `/polizas/${id}/cancelar`, {
    fecha: masDias(0),
    motivo_id: motivo.id,
    observacion: 'Cancelada por la prueba E2E',
    ...extra,
  });
}

async function abrirDialogo(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await page.getByTestId('btn-cancelar-poliza').click();
  await expect(page.getByTestId('cancelar-poliza')).toBeVisible();
}

test.describe('Requirement · Cancelar una póliza en vigor', () => {
  test('@regresion Cancelación con motivo y observación', async ({ page }, testInfo) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page);
    await abrirDialogo(page, poliza.id);

    await expect(page.getByTestId('cancelar-fecha')).toHaveValue(masDias(0));
    await page.getByTestId('cancelar-motivo').selectOption({ label: 'Vendió el objeto' });
    await page.getByTestId('cancelar-observacion').fill('El cliente vendió el inmueble asegurado');
    await page.screenshot({ path: testInfo.outputPath('hu-045-dialogo.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-cancelacion').click();

    const aviso = page.getByTestId('poliza-cancelada');
    await expect(aviso).toContainText('Póliza cancelada');
    await expect(page.getByTestId('poliza-cancelada-motivo')).toHaveText('Vendió el objeto');
    await expect(page.getByTestId('poliza-cancelada-usuario')).toHaveText('Laura Gómez');
    await expect(page.getByTestId('poliza-cancelada-observacion')).toHaveText('El cliente vendió el inmueble asegurado');
    await expect(page.getByTestId('poliza-estado')).toHaveText('Cancelada');
    await expect(page.getByTestId('btn-cancelar-poliza')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-045-cancelada.png'), fullPage: true });

    await abrirPestana(page, 'bitacora');
    const evento = page.getByTestId('historial-item').filter({ hasText: 'Canceló la póliza: Vendió el objeto' });
    await expect(evento).toHaveCount(1);
    await expect(evento.getByTestId('historial-cambio').filter({ hasText: 'Estado' })).toContainText('Vigente → Cancelada');
  });

  test('@regresion Datos incompletos o fuera de rango', async ({ page }) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page);
    const { cuerpo: motivosAnexo } = await llamarApi<Motivo[]>(page, 'GET', '/parametros/motivos?accion=anexo&activo=true');
    const soloAnexo = motivosAnexo.find((m) => !['Vendió el objeto', 'Falleció asegurado', 'Cambio de asesor'].includes(m.nombre))!;

    for (const [extra, campo] of [
      [{ observacion: '   ' }, 'observacion'],
      [{ motivo_id: soloAnexo.id }, 'motivo_id'],
      [{ fecha: masDias(1) }, 'fecha'],
      [{ fecha: masDias(-31) }, 'fecha'],
    ] as const) {
      const { estado, cuerpo } = await cancelarPorApi(page, poliza.id, extra);
      expect(estado, JSON.stringify(extra)).toBe(422);
      expect(cuerpo.campo).toBe(campo);
    }

    // La pantalla tampoco envía sin motivo ni observación.
    await abrirDialogo(page, poliza.id);
    await page.getByTestId('btn-confirmar-cancelacion').click();
    await expect(page.getByTestId('cancelar-motivo-error')).toBeVisible();
    await expect(page.getByTestId('cancelar-observacion-error')).toBeVisible();
    const { cuerpo } = await llamarApi<Detalle>(page, 'GET', `/polizas/${poliza.id}`);
    expect(cuerpo.estado).toBe('Vigente');
  });

  test('@regresion Póliza que no está en vigor', async ({ page }) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page);
    expect((await cancelarPorApi(page, poliza.id)).estado).toBe(200);

    const otraVez = await cancelarPorApi(page, poliza.id);
    expect(otraVez.estado).toBe(409);
    expect(otraVez.cuerpo.codigo).toBe('no_cancelable');
    await page.goto(`/polizas/${poliza.id}`);
    await expect(page.getByTestId('poliza-cancelada')).toBeVisible();
    await expect(page.getByTestId('btn-cancelar-poliza')).toHaveCount(0);

    const vencida = crearPolizaEnBase({ numero: numeroUnico('VEN'), clienteId: await crearClientePorApi(page), inicio: -400, fin: -5 });
    expect((await cancelarPorApi(page, vencida)).estado).toBe(409);
    await page.goto(`/polizas/${vencida}`);
    await expect(page.getByTestId('poliza-estado')).toHaveText('Vencida');
    await expect(page.getByTestId('btn-cancelar-poliza')).toHaveCount(0);
  });

  test('@regresion Sin motivos de cancelación en el catálogo', async ({ page }, testInfo) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page);
    const activos = await motivosDeCancelacion(page);
    // Se inactivan los motivos de cancelación de la semilla y se reactivan al final.
    try {
      for (const m of activos) {
        expect((await llamarApi(page, 'PATCH', `/parametros/motivos/${m.id}/estado`, { activo: false })).estado).toBe(200);
      }
      await abrirDialogo(page, poliza.id);

      const aviso = page.getByTestId('cancelar-sin-motivos');
      await expect(aviso).toContainText('No hay motivos de cancelación configurados');
      await expect(page.getByTestId('btn-confirmar-cancelacion')).toBeDisabled();
      await page.screenshot({ path: testInfo.outputPath('hu-045-sin-motivos.png'), fullPage: true });
      await page.getByTestId('link-configurar-motivos').click();
      await expect(page).toHaveURL(/\/configuracion\/motivos$/);
    } finally {
      for (const m of activos) {
        await llamarApi(page, 'PATCH', `/parametros/motivos/${m.id}/estado`, { activo: true });
      }
    }
    expect(await motivosDeCancelacion(page)).toHaveLength(activos.length);
  });

  test('@regresion Sin permiso para cancelar', async ({ page }) => {
    await entrarComo(page);
    // Una póliza donde el asesor comercial figura como asesor: aun así sólo la consulta (HU-049).
    const id = crearPolizaEnBase({
      numero: numeroUnico('SIN'),
      clienteId: await crearClientePorApi(page),
      correoAsesor: 'carlos.rincon@amerseguros.com',
    });
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    await page.goto(`/polizas/${id}`);

    await expect(page.getByTestId('poliza-numero')).toBeVisible();
    await expect(page.getByTestId('btn-renovar-poliza')).toHaveCount(0);
    await expect(page.getByTestId('btn-cancelar-poliza')).toHaveCount(0);
    expect((await cancelarPorApi(page, id)).estado).toBe(403);
  });
});

test.describe('Requirement · Efectos de la cancelación', () => {
  test('@regresion Cuotas y pagos tras cancelar', async ({ page }, testInfo) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page, { periodicidad: 'Mensual' });
    const pago = await llamarApi(page, 'POST', `/polizas/${poliza.id}/pagos`, { valor: '50000', fecha: masDias(0) });
    expect(pago.estado).toBe(201);
    const antes = await llamarApi<{ total: number }>(page, 'GET', `/cobros/por-cobrar?q=${encodeURIComponent(poliza.numero)}`);
    expect(antes.cuerpo.total).toBeGreaterThan(0);

    expect((await cancelarPorApi(page, poliza.id)).estado).toBe(200);

    const despues = await llamarApi<{ total: number }>(page, 'GET', `/cobros/por-cobrar?q=${encodeURIComponent(poliza.numero)}`);
    expect(despues.cuerpo.total).toBe(0);
    const cartera = await llamarApi<{ pagos: unknown[] }>(page, 'GET', `/polizas/${poliza.id}/cobros`);
    expect(cartera.cuerpo.pagos).toHaveLength(1);
    await page.goto(`/polizas/${poliza.id}`);
    await expect(page.getByTestId('btn-renovar-poliza')).toBeDisabled();
    await abrirPestana(page, 'anexos');
    await expect(page.getByTestId('btn-crear-anexo')).toBeDisabled();
    await expect(page.getByTestId('anexos-no-disponible')).toContainText('La póliza está cancelada');
    await page.screenshot({ path: testInfo.outputPath('hu-045-efectos.png'), fullPage: true });
  });
});

test.describe('Requirement · Filtro por estado', () => {
  test('@regresion Chip "Canceladas"', async ({ page }, testInfo) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page);
    expect((await cancelarPorApi(page, poliza.id)).estado).toBe(200);
    const { cuerpo: conteos } = await llamarApi<Record<string, number>>(page, 'GET', '/polizas/resumen');
    expect(conteos.cancelada).toBeGreaterThan(0);

    await page.goto('/polizas');
    await expect(page.getByTestId('chip-cancelada')).toContainText(`Canceladas${conteos.cancelada}`);
    await page.getByTestId('chip-cancelada').click();

    await expect(page).toHaveURL(/estado=cancelada/);
    const filas = page.getByTestId('poliza-fila');
    await expect(filas.first()).toBeVisible();
    for (const estado of await filas.getByTestId('poliza-estado').allTextContents()) {
      expect(estado.trim()).toBe('Cancelada');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-045-chip-canceladas.png'), fullPage: true });
  });
});

test.describe('Requirement · Permiso para cancelar pólizas', () => {
  test('@regresion Sólo el Administrador cancela', async ({ page }) => {
    await entrarComo(page);
    const id = crearPolizaEnBase({ numero: numeroUnico('PER'), clienteId: await crearClientePorApi(page) });
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('btn-cancelar-poliza')).toBeVisible();
    await page.context().clearCookies();

    // HU-049: el asesor comercial no cancela; Cobros y el Técnico sí.
    await entrarComo(page, 'asesor');
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('poliza-numero')).toBeVisible();
    await expect(page.getByTestId('btn-cancelar-poliza')).toHaveCount(0);
    expect((await cancelarPorApi(page, id)).estado).toBe(403);
    await page.context().clearCookies();

    await entrarComo(page, 'cobros');
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('btn-cancelar-poliza')).toBeVisible();
    await page.context().clearCookies();

    await entrarComo(page, 'tecnico');
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('btn-cancelar-poliza')).toBeVisible();
    expect((await cancelarPorApi(page, id)).estado).toBe(200);
  });
});

test.describe('Requirement · Devolución de prima a prorrata', () => {
  test('@regresion Devolución sugerida y registrada', async ({ page }, testInfo) => {
    await entrarComo(page);
    // Vigencia de 330 días que empezó hace 30: quedan 300 sin causar.
    const poliza = await emitirPolizaPropia(page);
    await abrirDialogo(page, poliza.id);

    await expect(page.getByTestId('devolucion-dias')).toHaveText('330 · 30 · 300');
    const { cuerpo: propuesta } = await llamarApi<{ total_devolver: string; ajuste_comision: string }>(
      page,
      'GET',
      `/polizas/${poliza.id}/cancelacion/propuesta?fecha=${masDias(0)}`,
    );
    const total = Math.round(Number(propuesta.total_devolver));
    await expect(page.getByTestId('devolucion-total')).toHaveText(`$ ${total.toLocaleString('es-CO')}`);
    await expect(page.getByTestId('devolucion-ajuste-comision')).toBeVisible();
    await page.getByTestId('cancelar-motivo').selectOption({ label: 'Vendió el objeto' });
    await page.getByTestId('cancelar-observacion').fill('La aseguradora liquidó otro valor');
    await page.getByTestId('cancelar-valor-devolucion').fill('500000');
    await page.screenshot({ path: testInfo.outputPath('hu-045-devolucion.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-cancelacion').click();

    await expect(page.getByTestId('poliza-cancelada-devolucion')).toHaveText('$ 500.000');
    await expect(page.getByTestId('poliza-cancelada-ajuste')).toBeVisible();
    await abrirPestana(page, 'bitacora');
    const evento = page.getByTestId('historial-item').filter({ hasText: 'Canceló la póliza' });
    await expect(evento.getByTestId('historial-cambio').filter({ hasText: 'Devolución de prima' })).toContainText('$ 500.000');
  });
});

test.describe('Requirement · Reactivar una póliza cancelada', () => {
  test('@regresion Reactivación tras el pago', async ({ page }, testInfo) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page, { periodicidad: 'Mensual' });
    expect((await cancelarPorApi(page, poliza.id)).estado).toBe(200);
    const porCobrar = async () =>
      (await llamarApi<{ total: number }>(page, 'GET', `/cobros/por-cobrar?q=${encodeURIComponent(poliza.numero)}`)).cuerpo.total;
    expect(await porCobrar()).toBe(0);

    // Sin observación o con fecha futura no se reactiva.
    for (const cuerpo of [{ observacion: ' ' }, { observacion: 'Pagó', fecha: masDias(1) }]) {
      expect((await llamarApi(page, 'POST', `/polizas/${poliza.id}/reactivar`, cuerpo)).estado).toBe(422);
    }

    await page.goto(`/polizas/${poliza.id}`);
    await page.getByTestId('btn-reactivar-poliza').click();
    await page.getByTestId('reactivar-observacion').fill('El cliente pagó y la aseguradora reactivó la póliza');
    await page.screenshot({ path: testInfo.outputPath('hu-045-reactivar.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-reactivacion').click();

    await expect(page.getByTestId('poliza-cancelada')).toHaveCount(0);
    await expect(page.getByTestId('poliza-estado')).not.toHaveText('Cancelada');
    await expect(page.getByTestId('btn-cancelar-poliza')).toBeVisible();
    expect(await porCobrar()).toBeGreaterThan(0);
    await abrirPestana(page, 'bitacora');
    await expect(page.getByTestId('historial-item').filter({ hasText: 'Reactivó la póliza' })).toHaveCount(1);
    await expect(page.getByTestId('historial-item').filter({ hasText: 'Canceló la póliza' })).toHaveCount(1);

    // Una póliza vigente no se reactiva.
    const { estado } = await llamarApi(page, 'POST', `/polizas/${poliza.id}/reactivar`, { observacion: 'Otra vez' });
    expect(estado).toBe(409);
  });
});
