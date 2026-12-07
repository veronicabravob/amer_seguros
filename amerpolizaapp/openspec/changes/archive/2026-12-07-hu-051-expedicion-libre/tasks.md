## 1. Backend

- [x] 1.1 `Poliza.clean` sin la regla de expedición posterior al inicio
- [x] 1.2 `anexos._validar_fechas`: expedición obligatoria y con año razonable, sin reglas frente al inicio ni a la póliza
- [x] 1.3 Importación: sin el aviso de expedición posterior y el anexo conserva la expedición del archivo
- [x] 1.4 pytest: póliza y anexo con expedición posterior al inicio se aceptan

## 2. Frontend

- [x] 2.1 `validarPaso(4)`: sólo obligatoria
- [x] 2.2 Paso 4 sin `max` en el calendario
- [x] 2.3 Vitest del asistente y de anexos

## 3. E2E

- [x] 3.1 HU-051 CA-3: la expedición posterior al inicio se acepta en el asistente y en el API
- [x] 3.2 HU-054 fechas: el anexo con expedición posterior a su inicio se registra

## 4. Cierre

- [x] 4.1 Docs HU-051 (fuente: audio del 06-dic), HU-054 y HU-014 RN-2
- [x] 4.2 Gate: ruff, pytest, tsc, oxlint, vitest, e2e
- [x] 4.3 Archivar el cambio y fusionar las specs
