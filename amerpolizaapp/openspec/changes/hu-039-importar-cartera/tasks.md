## 1. Importación

- [x] 1.1 Opción `cartera` de `RegistroImportado.fuente` y migración `importacion.0002`; verificar con `makemigrations --check`
- [x] 1.2 `apps/importacion/cartera.py`: lectura y cruce (D1), plan del origen (D3), pagos del sistema anterior (D2), reconciliación (D4), procedencia (D5) y actividad (D6); verificar con pytest sobre un libro sintético
- [x] 1.3 Comando `importar_cartera` (simulación, `--aplicar`, `--usuario`, resumen y avisos); verificar con pytest del comando

## 2. Verificación con la base real

- [x] 2.1 Sobre una copia de la base: simulación, `--aplicar` y segunda corrida; Por cobrar queda con las 53 pólizas, 75 cuotas y $ 154.906.449,81 del listado

## 3. Documentación y cierre

- [x] 3.1 `docs/hu/HU-039-importar-cartera.md`, índice de HU y backlog
- [x] 3.2 Gate (ruff, makemigrations, pytest con cobertura, openspec validate)
- [x] 3.3 Archivar el cambio y fusionar las specs
