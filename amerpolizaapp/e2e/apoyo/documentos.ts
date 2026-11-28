/** Utilidades E2E de los documentos obligatorios de la póliza (HU-032). Archivos ficticios. */

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, type Page } from '@playwright/test';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'fixtures');
export const PDF_FICTICIO = path.join(FIXTURES, 'poliza-ficticia.pdf');

export type TipoDocumento = 'poliza' | 'tarjeta_propiedad' | 'cedula';
export const TRES_DOCUMENTOS: TipoDocumento[] = ['poliza', 'tarjeta_propiedad', 'cedula'];

/** El PDF ficticio con otro nombre, para distinguir cada documento en el expediente. */
export function pdfComo(nombre: string) {
  return { name: nombre, mimeType: 'application/pdf', buffer: readFileSync(PDF_FICTICIO) };
}

/** Elige en el paso 4 del asistente el archivo de cada documento obligatorio. */
export async function cargarDocumentosEnAsistente(page: Page, tipos: TipoDocumento[] = TRES_DOCUMENTOS) {
  await expect(page.getByTestId('documentos-obligatorios')).toBeVisible();
  for (const tipo of tipos) {
    await page.getByTestId(`documento-${tipo}-archivo`).setInputFiles(pdfComo(`${tipo}-ficticio.pdf`));
    await expect(page.getByTestId(`documento-${tipo}-nombre`)).toHaveText(`${tipo}-ficticio.pdf`);
  }
}

/**
 * `POST` multipart a `/api/polizas/con-documentos` (o a `…/{id}/renovar/con-documentos`) con la
 * sesión de la página: `datos` en JSON y el PDF ficticio en cada `documento_<tipo>`.
 */
export async function emitirConDocumentosPorApi<T = { id: number; numero: string }>(
  page: Page,
  datos: Record<string, unknown>,
  tipos: TipoDocumento[] = TRES_DOCUMENTOS,
  ruta = '/polizas/con-documentos',
): Promise<{ estado: number; cuerpo: T }> {
  const multipart: Record<string, string | ReturnType<typeof pdfComo>> = { datos: JSON.stringify(datos) };
  for (const tipo of tipos) multipart[`documento_${tipo}`] = pdfComo(`${tipo}-ficticio.pdf`);
  const respuesta = await page.request.post(`/api${ruta}`, { headers: { 'X-AMER-Solicitud': '1' }, multipart });
  return { estado: respuesta.status(), cuerpo: (await respuesta.json()) as T };
}
