/** Utilidades de las pruebas E2E de exportación (HU-025). */

import { readFile } from 'node:fs/promises';
import { expect, type Download, type Page } from '@playwright/test';

/** La fecha de hoy en Colombia, como la pone el backend en el nombre del archivo. */
export const hoyEnColombia = () =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(new Date());

/** Elige el formato en el diálogo abierto, descarga y espera a que el diálogo se cierre. */
export async function descargarDesdeDialogo(page: Page, formato: 'xlsx' | 'csv'): Promise<Download> {
  await page.getByTestId(`exportar-formato-${formato}`).click();
  const [descarga] = await Promise.all([
    page.waitForEvent('download'),
    page.getByTestId('btn-descargar').click(),
  ]);
  await expect(page.getByTestId('exportar-dialogo')).toHaveCount(0);
  return descarga;
}

/** CSV (RFC 4180: comillas dobles, `""` escapadas) a filas de texto. */
export function parsearCsv(texto: string): string[][] {
  const filas: string[][] = [];
  let fila: string[] = [];
  let campo = '';
  let entreComillas = false;
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (entreComillas) {
      if (c === '"' && texto[i + 1] === '"') {
        campo += '"';
        i++;
      } else if (c === '"') {
        entreComillas = false;
      } else {
        campo += c;
      }
    } else if (c === '"') {
      entreComillas = true;
    } else if (c === ',') {
      fila.push(campo);
      campo = '';
    } else if (c === '\n') {
      fila.push(campo);
      filas.push(fila);
      fila = [];
      campo = '';
    } else if (c !== '\r') {
      campo += c;
    }
  }
  if (campo !== '' || fila.length > 0) {
    fila.push(campo);
    filas.push(fila);
  }
  return filas;
}

/** Filas del CSV descargado, sin el BOM. */
export async function leerCsv(descarga: Download): Promise<string[][]> {
  const texto = await readFile(await descarga.path(), 'utf-8');
  return parsearCsv(texto.replace(/^﻿/, ''));
}
