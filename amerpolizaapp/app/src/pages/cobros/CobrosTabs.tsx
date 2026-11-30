/**
 * Pestañas del módulo Cobros (HU-033 D10, HU-034 D10, HU-035 D10, HU-036 D10): Por cobrar,
 * Recibos y caja, con `giros.registrar` Por pagar a aseguradoras y con `comisiones.cobrar`
 * Comisiones por cobrar. Una pestaña sin su acción no se muestra.
 */

import { Link } from 'react-router-dom';
import { usePuede } from '../../components/auth/permisos';

type Clave = 'por-cobrar' | 'recibos' | 'por-pagar' | 'comisiones';
type Props = { activa: Clave; conteo?: number };

export default function CobrosTabs({ activa, conteo }: Props) {
  const puede = usePuede();
  const clase = (clave: Clave) => `tab${activa === clave ? ' on' : ''}`;
  const actual = (clave: Clave) => (activa === clave ? 'page' : undefined);
  return (
    <div className="tabs">
      <Link to="/cobros" className={clase('por-cobrar')} data-testid="tab-por-cobrar" aria-current={actual('por-cobrar')}>
        Por cobrar{conteo !== undefined && activa === 'por-cobrar' && <span className="tab-ct">{conteo}</span>}
      </Link>
      <Link to="/cobros/recibos" className={clase('recibos')} data-testid="tab-recibos-caja" aria-current={actual('recibos')}>
        Recibos y caja
      </Link>
      {puede('giros.registrar') && (
        <Link to="/cobros/por-pagar" className={clase('por-pagar')} data-testid="tab-por-pagar" aria-current={actual('por-pagar')}>
          Por pagar a aseguradoras
        </Link>
      )}
      {puede('comisiones.cobrar') && (
        <Link to="/cobros/comisiones" className={clase('comisiones')} data-testid="tab-comisiones" aria-current={actual('comisiones')}>
          Comisiones por cobrar
        </Link>
      )}
    </div>
  );
}
