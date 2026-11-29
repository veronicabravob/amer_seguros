# HU-039 — Importar la cartera por cobrar del sistema anterior

|  |  |
|---|---|
| **Épica** | E10 — Cobros |
| **Prioridad** | Must (pedido del cliente: la cartera de Por cobrar no es la real) |
| **Depende de** | HU-033 (cuotas y cartera), la importación del sistema anterior (`importar_excel`) |
| **Habilita** | HU-034, HU-035, HU-036 (arrancan con la cartera real) |

## Historia

**Como** persona de Cobros de la agencia
**quiero** que la cartera de la aplicación sea la que tenía por cobrar en el sistema anterior
**para** cobrar sólo lo que de verdad se debe, desde el primer día.

## Contexto

HU-033 generó las cuotas de todas las pólizas importadas desde su periodicidad y sin pagos (el
origen decía «Sin pagos Asignados»): Por cobrar mostraba 1.899 cuotas de 1.072 pólizas, unos
$ 3.962 millones. El cliente exportó del sistema anterior el listado real «Por cobrar» (una fila
por cuota pendiente): 75 cuotas de 53 pólizas por $ 154.906.449,81.

No hay pantalla nueva: es un comando de la migración. El resultado se ve en Cobros → Por cobrar y
en la pestaña «Cartera y cobro» y el historial de cada póliza.

## Criterios de aceptación

### CA-1 — Póliza del listado
**CUANDO** se aplica el listado con las cuotas 11/12 y 12/12 de una póliza mensual importada
**ENTONCES** la póliza tiene 12 cuotas: la 11 y la 12 deben el «saldo pendiente oficina» y vencen en su «fecha límite de pago»; las cuotas 1 a 10 quedan pagadas en el sistema anterior.

### CA-2 — Plan del origen
**CUANDO** el `NUMERO DE PAGO` dice que el plan tiene otro número de cuotas (1/2 en una póliza anual, 1/1 en una de varios años)
**ENTONCES** la póliza queda con la periodicidad que da ese número (Semestral, Única); si ninguna lo da (10 cuotas en 12 meses), conserva la más cercana con el plan del origen y se reporta.

### CA-3 — Lo demás quedó pagado
**CUANDO** se aplica el listado
**ENTONCES** toda póliza importada que no aparece queda sin saldo, con un pago «Sin dato» · «Pagado en el sistema anterior» que no genera recibos, deuda con la aseguradora ni comisiones; las pólizas creadas en la aplicación y los pagos registrados en ella no se tocan.

### CA-4 — Simulación, idempotencia y reconciliación
**CUANDO** se corre el comando
**ENTONCES** sin `--aplicar` sólo imprime el resumen (Por cobrar antes y después y los avisos); una segunda corrida no cambia nada; con un listado más nuevo la póliza que sale queda pagada y la que entra vuelve a deber.

### CA-5 — Datos del origen
**CUANDO** una fila no cruza con una póliza importada, es de un anexo, trae `/0` o un `n/N` incoherente, no trae fecha límite, o el total del origen difiere del de la póliza
**ENTONCES** se reporta en el resumen; `/0` en la única fila es una cuota única; sin fecha vence en la fecha del plan; el total distinto no cambia la prima; los errores dejan la póliza sin ajustar (ni pagada).

### CA-6 — Trazabilidad
**CUANDO** una póliza cambia
**ENTONCES** su historial muestra un evento «Pago» que termina en «(importado del sistema anterior)» (con las observaciones del pago del origen) y cada fila queda en la procedencia con su `IDENTIFICADOR`.

## Reglas de negocio

- RN-1 — El listado es la verdad: las pólizas listadas deben exactamente sus cuotas listadas;
  las demás pólizas importadas no deben nada.
- RN-2 — Lo pagado en el sistema anterior es un pago por póliza con quién recibió «Sin dato»,
  medio «Otro» y referencia «Pagado en el sistema anterior». Nadie puede registrar uno así desde
  la aplicación. HU-034 a HU-037 deben excluirlo (sin recibo, sin giro, sin comisión).
- RN-3 — Sólo se reemplaza el pago del sistema anterior; un pago registrado en la aplicación
  nunca. Una póliza del listado que ya tiene pagos de la aplicación se reporta para ajustarla a
  mano.
- RN-4 — Las pólizas canceladas que no están en el listado no se tocan.
- RN-5 — Se corre después de `importar_excel` (que vuelve a fijar la periodicidad del origen).

## Comando

```
python manage.py importar_cartera --origen "<listado Por cobrar>.xlsx"            # simulación
python manage.py importar_cartera --origen "<listado Por cobrar>.xlsx" --aplicar  # guarda
```

`--usuario <correo>`: la cuenta autora de los ajustes (por omisión, el primer Administrador
activo). Lee la hoja «Por cobrar» (o la única hoja del libro); los encabezados se comparan sin
tildes ni mayúsculas. El archivo tiene datos reales de clientes: nunca se sube al repositorio.

## Hecho cuando

- [x] Unitarias con un libro sintético: cruce, plan del origen, pagadas, reconciliación,
  idempotencia, pagos de la aplicación, canceladas, avisos y comando.
- [x] Corrida sobre una copia de la base: Por cobrar queda con 53 pólizas, 75 cuotas y
  $ 154.906.449,81; la segunda corrida no cambia nada.
- [x] Sin cambios de interfaz: no requiere pruebas E2E.
