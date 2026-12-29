import { useLocation, useNavigate } from 'react-router-dom';
import { useGlobalSearch } from '../../context/useGlobalSearch';
import { useSesion } from '../../context/useSesion';
import { LIMITE_BUSQUEDA } from '../../data/limites';

const AGENCIA_POR_DEFECTO = 'AMER Seguros';

export default function Topbar() {
  const { search, setSearch } = useGlobalSearch();
  const { usuario } = useSesion();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  // HU-002 CA-4: el nombre de la agencia viene de /api/auth/me; la sede (HU-001) lo acompaña.
  const agencia = usuario?.agencia?.trim() || AGENCIA_POR_DEFECTO;
  const sede = usuario?.sede?.trim() ?? '';

  return (
    <header className="topbar">
      <div className="tb-search">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="11" cy="11" r="8" />
          <path d="M21 21l-4-4" />
        </svg>
        <input
          placeholder="Buscar póliza, cliente, documento, placa…"
          aria-label="Buscar póliza, cliente o documento"
          maxLength={LIMITE_BUSQUEDA}
          data-testid="busqueda-global"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => {
            // HU-003 D6: el alcance es el listado de pólizas; Enter lleva allí desde otra pantalla.
            if (e.key === 'Enter' && pathname !== '/polizas') navigate('/polizas');
          }}
        />
      </div>
      <div style={{ flex: 1 }} />
      <button className="iconbtn" type="button">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.7 21a2 2 0 0 1-3.4 0" />
        </svg>
        <span className="dot" />
      </button>
      <div className="orgpill">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 21h18M5 21V7l7-4 7 4v14M9 9h.01M15 9h.01M9 13h.01M15 13h.01" />
        </svg>
        <span data-testid="topbar-agencia">{agencia}</span>
        {sede && <span data-testid="topbar-sede">· {sede}</span>}
        <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M2 4l4 4 4-4" />
        </svg>
      </div>
    </header>
  );
}
