/**
 * Borra la base de datos de las pruebas E2E (api/db.e2e.sqlite3 y sus archivos auxiliares)
 * antes de migrar y sembrar, para que cada corrida empiece limpia y el bloqueo de RN-2 de
 * una corrida anterior no se filtre a la siguiente.
 *
 * Es un script de Node (y no un `python -c` en línea) para no depender de las comillas del
 * shell: funciona igual en cmd.exe, PowerShell y sh.
 *
 * Uso (desde cualquier carpeta): node e2e/apoyo/reset-db.mjs
 */

import { existsSync, rmSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const BASE = path.join(RAIZ, 'api', 'db.e2e.sqlite3');

for (const archivo of [BASE, `${BASE}-journal`, `${BASE}-wal`, `${BASE}-shm`]) {
  if (!existsSync(archivo)) continue;
  try {
    // En Windows el archivo puede seguir bloqueado un instante por un proceso que acaba de
    // cerrarse: se reintenta antes de rendirse.
    rmSync(archivo, { force: true, maxRetries: 10, retryDelay: 200 });
  } catch (fallo) {
    console.error(
      `No se pudo borrar ${archivo}. ¿Queda un servidor del API corriendo con AMER_DB=e2e?`,
    );
    throw fallo;
  }
}

console.log('Base de datos E2E reiniciada.');
