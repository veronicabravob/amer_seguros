/** HU-047 — Utilidades E2E del filtro de selección múltiple común (`FiltroMultiple`). */

import { expect, type Page } from '@playwright/test';

/**
 * Abre el filtro `testId`, busca y marca cada etiqueta (texto exacto de la opción), en modo
 * Excluir si se pide, y aplica. Equivale al `selectOption` de los selectores de antes.
 */
export async function elegirEnFiltro(
  page: Page,
  testId: string,
  etiquetas: string[],
  { excluir = false }: { excluir?: boolean } = {},
): Promise<void> {
  await page.getByTestId(testId).click();
  const panel = page.getByTestId(`${testId}-panel`);
  await expect(panel).toBeVisible();
  if (excluir) await panel.getByTestId(`${testId}-excluir`).click();
  for (const etiqueta of etiquetas) {
    await panel.getByTestId(`${testId}-buscar`).fill(etiqueta);
    const opcion = panel.getByRole('option', { name: etiqueta, exact: true });
    await opcion.click();
    await expect(opcion).toHaveAttribute('aria-selected', 'true');
  }
  await panel.getByTestId(`${testId}-aplicar`).click();
  await expect(panel).toHaveCount(0);
}

/** Deja el filtro en «Todos» (su botón «Limpiar»). */
export async function limpiarFiltro(page: Page, testId: string): Promise<void> {
  await page.getByTestId(testId).click();
  await page.getByTestId(`${testId}-limpiar`).click();
  await expect(page.getByTestId(`${testId}-panel`)).toHaveCount(0);
}
