/** Utilidades de las pruebas E2E de recibos y cuadre de caja (HU-034). Datos sintéticos. */

import { nombreUnico } from './catalogos';
import { PASSWORD, enLaBaseDePruebas } from './sesion';

export type Cajero = { correo: string; sedeId: number; sede: string };

/**
 * Una sede nueva con su usuario de Cobros: cada prueba cuadra su propia caja (una caja por sede y
 * día) sin chocar con las demás.
 */
export function cajeroEnSedeNueva(): Cajero {
  const sede = nombreUnico('Sede E2E');
  const sufijo = sede.split(' ').pop()!.toLowerCase();
  const correo = `cajero.${sufijo}@amerseguros.com`;
  const sedeId = Number(
    enLaBaseDePruebas(
      [
        'from apps.sedes.models import Sede',
        'from apps.usuarios.models import Usuario',
        `sede = Sede.objects.create(nombre="${sede}", correo="caja.${sufijo}@amerseguros.com",`,
        '    telefono="+57 (608) 700 0000", direccion="Calle 1 # 1-1", ciudad="Duitama")',
        `Usuario.objects.create_user(correo="${correo}", password="${PASSWORD}",`,
        '    nombre="Cajero E2E", rol=Usuario.Rol.COBROS, sede=sede, estado=Usuario.Estado.ACTIVO)',
        'print(sede.pk)',
      ].join('\n'),
    ),
  );
  return { correo, sedeId, sede };
}

/** `RC01-000001` del consecutivo `n` de la sede. */
export const numeroDeRecibo = (sedeId: number, n: number) =>
  `RC${String(sedeId).padStart(2, '0')}-${String(n).padStart(6, '0')}`;

/** Pasa a ayer la fecha de un cuadre para poder cerrar la caja de la sede otra vez hoy. */
export function cuadreDeAyer(cuadreId: number): void {
  enLaBaseDePruebas(
    [
      'from datetime import timedelta',
      'from django.utils import timezone',
      'from apps.cobros.models import CuadreCaja',
      `CuadreCaja.objects.filter(pk=${cuadreId}).update(fecha=timezone.localdate() - timedelta(days=1))`,
      'print("ok")',
    ].join('\n'),
  );
}
