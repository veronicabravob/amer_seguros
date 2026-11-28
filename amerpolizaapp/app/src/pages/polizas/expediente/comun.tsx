/** Piezas comunes de las pestañas del expediente de la póliza (E9). */

import type { ReactNode } from 'react';

export { AvisoError } from '../../config/CatalogoSimple';

/** Encabezado de la tarjeta de una pestaña con su acción a la derecha. */
export function EncabezadoPestana({ titulo, children }: { titulo: ReactNode; children?: ReactNode }) {
  return (
    <div className="sc-hd" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
      <span style={{ flex: 1 }}>{titulo}</span>
      {children}
    </div>
  );
}

/** Mensaje de error de un campo, enlazado por `aria-describedby`. */
export function ErrorCampo({ id, mensaje }: { id: string; mensaje: string | undefined }) {
  if (mensaje === undefined) return null;
  return (
    <span id={`${id}-error`} className="hint err" data-testid={`${id}-error`}>
      {mensaje}
    </span>
  );
}

/** Botones Cancelar / Guardar del pie de los modales del expediente. */
export function PieModal({
  onCancelar,
  onGuardar,
  guardando,
  texto,
  testId,
}: {
  onCancelar: () => void;
  onGuardar: () => void;
  guardando: boolean;
  texto: string;
  testId: string;
}) {
  return (
    <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
      <button className="btn" style={{ flex: 1 }} type="button" onClick={onCancelar}>
        Cancelar
      </button>
      <button
        className="btn btn-pri"
        style={{ flex: 2, justifyContent: 'center' }}
        type="button"
        onClick={onGuardar}
        disabled={guardando}
        data-testid={testId}
      >
        {guardando ? 'Guardando…' : texto}
      </button>
    </div>
  );
}
