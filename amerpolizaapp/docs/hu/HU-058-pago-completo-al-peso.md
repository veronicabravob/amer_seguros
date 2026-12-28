# HU-058 — El pago completo deja la póliza Pagada

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER |
| **Prioridad** | Must (error reportado en producción, 11-dic) |
| **Depende de** | HU-029 (bitácora de cobro, RN-3), HU-033 (cartera y cuotas), HU-034 (recibos) |
| **Tipo** | Corrección de una regla existente |

## Historia

**Como** persona de cartera
**quiero** registrar el pago por el valor completo que veo en pantalla y que la póliza pase a Pagada
**para** dejar al día las pólizas que ya están pagas sin que sigan apareciendo en mora.

## Pedido (audio del 11-dic, resumido)

Cartera está revisando póliza por póliza cuáles ya están pagas. Al registrar el pago por el valor
total, por ejemplo $ 350.200, el sistema no lo deja guardar; hay que poner $ 350.199. Y aunque se
registre el pago, la póliza sigue apareciendo en mora en lugar de pasar a pagada.

## Causa

El total a pagar de algunas pólizas tiene centavos (prima + IVA + gastos), por ejemplo
$ 350.199,60. La pantalla lo muestra al peso ($ 350.200), pero el servidor comparaba el pago con el
valor exacto. Pagar $ 350.200 «excedía el saldo», y pagar $ 350.199 dejaba $ 0,60 pendientes, que
la pantalla muestra como «$ 1». Con eso la cuota seguía vencida y la póliza en mora. El mensaje de
error decía «saldo pendiente ($ 0)» porque redondeaba distinto que la pantalla.

## Regla nueva

El peso es la unidad de cobro: **un saldo de menos de un peso no se cobra**.

## Criterios de aceptación

### CA-1 — Se puede pagar el valor que se ve
**CUANDO** el saldo es $ 350.199,60 y se registra un pago de $ 350.200
**ENTONCES** el pago se guarda por $ 350.200, la cuota queda Pagada, la póliza pasa a **Pagada** y
los centavos de más no quedan como pago pendiente de aplicar.

### CA-2 — El tope sigue siendo el saldo (RN-3)
**CUANDO** se registra un pago mayor que el saldo redondeado al peso (p. ej. $ 350.201)
**ENTONCES** se rechaza con «El pago no puede exceder el saldo pendiente ($ 350.200)».

### CA-3 — Los centavos que ya quedaron pendientes no ponen la póliza en mora
**CUANDO** una cuota debe menos de un peso (pagos registrados antes de esta corrección)
**ENTONCES** la cuota cuenta como Pagada en la póliza, en Cobros (Por cobrar, cartera por edades,
cuotas vencidas), en el tablero y en las notificaciones, y la póliza pasa a Pagada sin hacer nada
más. No se puede registrar otro pago («La póliza no tiene saldo pendiente»).

### CA-4 — Un peso o más sigue pendiente
**CUANDO** el saldo es de un peso o más (p. ej. $ 1,60)
**ENTONCES** la cuota y la póliza siguen como antes (Vencida / En mora).

## Fuera de alcance

- Marcar de una vez todas las pólizas importadas como pagadas para empezar la cartera desde cero.
  Queda como opción si AMER la pide; con esta corrección no hace falta para las pólizas que cartera
  ya registró.
