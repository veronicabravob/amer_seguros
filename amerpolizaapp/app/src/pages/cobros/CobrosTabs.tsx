/**
 * Pestañas del módulo Cobros (HU-033 D10, HU-034 D10): Por cobrar y Recibos y caja navegan; las
 * de HU-035 y HU-036 siguen como marcadores sin acción.
 */

import { Link } from 'react-router-dom';

const PROXIMAS = ['Por pagar a aseguradoras', 'Comisiones por cobrar'];

type Props = { activa: 'por-cobrar' | 'recibos'; conteo?: number };

export default function CobrosTabs({ activa, conteo }: Props) {
  const clase = (clave: Props['activa']) => `tab${activa === clave ? ' on' : ''}`;
  return (
    <div className="tabs">
      <Link to="/cobros" className={clase('por-cobrar')} data-testid="tab-por-cobrar" aria-current={activa === 'por-cobrar' ? 'page' : undefined}>
        Por cobrar{conteo !== undefined && activa === 'por-cobrar' && <span className="tab-ct">{conteo}</span>}
      </Link>
      <Link to="/cobros/recibos" className={clase('recibos')} data-testid="tab-recibos-caja" aria-current={activa === 'recibos' ? 'page' : undefined}>
        Recibos y caja
      </Link>
      {PROXIMAS.map((nombre) => (
        <div key={nombre} className="tab" aria-disabled="true" title="Disponible en una próxima entrega">
          {nombre}
        </div>
      ))}
    </div>
  );
}
