/** HU-047 — ayuda de pruebas: elegir opciones en un `FiltroMultiple` como lo haría una persona. */

import { screen, within } from '@testing-library/react';
import type { UserEvent } from '@testing-library/user-event';

/**
 * Abre el filtro `testId`, marca las opciones cuyo nombre contiene cada texto (en modo excluir si
 * se pide) y aplica.
 */
export async function elegirEnFiltro(
  usuario: UserEvent,
  testId: string,
  nombres: string[],
  { excluir = false }: { excluir?: boolean } = {},
): Promise<void> {
  await usuario.click(screen.getByTestId(testId));
  if (excluir) await usuario.click(screen.getByTestId(`${testId}-excluir`));
  for (const nombre of nombres) {
    const panel = await screen.findByTestId(`${testId}-panel`);
    await usuario.click(await within(panel).findByRole('option', { name: new RegExp(nombre) }));
  }
  await usuario.click(screen.getByTestId(`${testId}-aplicar`));
}
