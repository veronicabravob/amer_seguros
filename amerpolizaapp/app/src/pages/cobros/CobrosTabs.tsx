/**
 * Pestañas del módulo Cobros (HU-033 D10, HU-034 D10, HU-035 D10): Por cobrar, Recibos y caja y,
 * con `giros.registrar`, Por pagar a aseguradoras navegan; Comisiones por cobrar (HU-036) sigue
 * como marcador sin acción.
 */

import { Link } from 'react-router-dom';
import { usePuede } from '../../components/auth/permisos';

const PROXIMAS = ['Comisiones por cobrar'];

type Clave = 'por-cobrar' | 'recibos' | 'por-pagar';
type Props = { activa: Clave; conteo?: number };

export default function CobrosTabs({ activa, conteo }: Props) {
  const puedeGirar = usePuede()('giros.registrar');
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
      {puedeGirar && (
        <Link to="/cobros/por-pagar" className={clase('por-pagar')} data-testid="tab-por-pagar" aria-current={actual('por-pagar')}>
          Por pagar a aseguradoras
        </Link>
      )}
      {PROXIMAS.map((nombre) => (
        <div key={nombre} className="tab" aria-disabled="true" title="Disponible en una próxima entrega">
          {nombre}
        </div>
      ))}
    </div>
  );
}
