/**
 * HU-047 — «Limpiar filtros» de la barra de herramientas: el mismo en todas las pantallas.
 * Sólo aparece con algún filtro activo y dice cuántos hay.
 */
export default function LimpiarFiltros({
  activos,
  onLimpiar,
  testId = 'filtros-limpiar',
}: {
  activos: number;
  onLimpiar: () => void;
  testId?: string;
}) {
  if (activos === 0) return null;
  return (
    <div className="filtros-activos">
      <span data-testid="filtros-activos">
        {activos === 1 ? '1 filtro activo' : `${activos} filtros activos`}
      </span>
      <button type="button" className="btn btn-gh btn-sm" onClick={onLimpiar} data-testid={testId}>
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
          <path d="M18 6L6 18M6 6l12 12" />
        </svg>
        Limpiar filtros
      </button>
    </div>
  );
}
