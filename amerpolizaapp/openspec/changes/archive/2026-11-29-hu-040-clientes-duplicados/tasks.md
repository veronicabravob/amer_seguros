## 1. Reglas e importación

- [x] 1.1 `apps/clientes/duplicados.py`: limpiar nombre, llave de nombre, documento plausible y error de digitación (D1); verificar con pytest
- [x] 1.2 `apps/importacion/clientes.py`: nombres limpios, reconocimiento por nombre (reglas a, b y c), unión en el listado y filas ya unificadas (D2, D4); verificar con libros sintéticos

## 2. Unificación

- [x] 2.1 `unificacion.py` y comando `unificar_clientes` (simulación, `--aplicar`, `--documento`, `--usuario`), moviendo toda relación (D3); verificar con pytest
- [x] 2.2 `sugerencias.py` y `--sugerir` (D5); verificar con pytest

## 3. Aviso en el alta

- [x] 3.1 Servicio y endpoint `GET /api/clientes/posibles-duplicados`; verificar con pytest
- [x] 3.2 Aviso en `ClienteFormPage` con enlaces; verificar con vitest y Playwright

## 4. Verificación con la base real

- [x] 4.1 Sobre una copia: `--sugerir`, unificar los duplicados claros, re-importar en simulación sin crear clientes y Por cobrar sin cambios

## 5. Documentación y cierre

- [x] 5.1 `docs/hu/HU-040-clientes-duplicados-importacion.md` e índice de HU
- [x] 5.2 Gate (ruff, makemigrations, pytest con cobertura, frontend, openspec validate)
- [x] 5.3 Archivar el cambio y fusionar las specs
