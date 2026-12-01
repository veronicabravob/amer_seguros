import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { listarUsuarios, PERFILES, type Perfil } from '../../api/usuarios';
import { useConsulta } from '../../api/useConsulta';
import FiltroMultiple from '../../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../../components/filtros/LimpiarFiltros';
import {
  claveDe,
  contarActivos,
  escribirSeleccion,
  leerSeleccion,
  opcionesDeTextos,
  todos,
  unoDe,
  type Seleccion,
} from '../../components/filtros/seleccion';
import StatusBadge from '../../components/ui/StatusBadge';
import { LIMITE_BUSQUEDA } from '../../data/limites';

type Estado = { vendedorCreado?: { id: number | null; nombre: string | null } } | null;

/**
 * HU-019 — listado de cuentas con buscador y filtro por perfil (los filtra el API).
 *
 * HU-041: señala los Asesores comerciales sin vendedor activo (con acceso a completarlo) y, al
 * volver de crear uno, avisa que su comisión quedó en 0 %.
 */
export default function UsuariosListPage() {
  const navigate = useNavigate();
  const vendedorCreado = (useLocation().state as Estado)?.vendedorCreado ?? null;
  // HU-047: búsqueda y perfiles en la URL (`?q=&rol=…&rol_excluir=…`).
  const [params, setParams] = useSearchParams();
  const search = params.get('q') ?? '';
  const perfil = leerSeleccion(params, 'rol', unoDe(PERFILES));

  function cambiar(q: string, rol: Seleccion<Perfil>) {
    const siguiente = new URLSearchParams();
    if (q !== '') siguiente.set('q', q);
    escribirSeleccion(siguiente, 'rol', rol);
    setParams(siguiente, { replace: true });
  }

  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarUsuarios({ q: search, rol: perfil }, signal),
    [search, claveDe(perfil)],
  );
  const filas = datos ?? [];

  return (
    <>
      <div className="det-back" onClick={() => navigate('/configuracion')}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a configuración
      </div>

      <div className="pagehd">
        <div>
          <h1 className="h1">Usuarios</h1>
          <p className="psub">Cuentas, roles y permisos del equipo</p>
        </div>
        <Link to="/configuracion/usuarios/nuevo" className="btn btn-pri" data-testid="btn-crear-usuario">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Crear usuario
        </Link>
      </div>

      {vendedorCreado !== null && (
        <div className="aviso-wn" role="status" data-testid="aviso-vendedor-creado">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <path d="M12 8v4M12 16h.01" />
          </svg>
          <span>
            Se creó el vendedor <b>{vendedorCreado.nombre}</b>; completa su comisión en{' '}
            <Link
              to={
                vendedorCreado.id !== null
                  ? `/configuracion/vendedores/nuevo?id=${vendedorCreado.id}`
                  : '/configuracion/vendedores'
              }
              data-testid="aviso-vendedor-enlace"
            >
              Configuración › Vendedores
            </Link>
          </span>
        </div>
      )}

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 320 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar usuario…"
            aria-label="Buscar usuario por nombre, correo o usuario"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="usuario-buscador"
            value={search}
            onChange={(e) => cambiar(e.target.value, perfil)}
          />
        </div>
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Perfil"
            todos="Todos los perfiles"
            plural="perfiles"
            opciones={opcionesDeTextos<Perfil>(PERFILES)}
            valor={perfil}
            onChange={(r) => cambiar(search, r)}
            testId="usuario-filtro-perfil"
          />
        </div>
        <LimpiarFiltros activos={contarActivos(perfil)} onLimpiar={() => cambiar(search, todos())} />
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="usuarios-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando usuarios…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="usuarios-vacio">
          {search.trim() !== '' || contarActivos(perfil) > 0
            ? 'Ningún usuario coincide con la búsqueda'
            : 'No hay usuarios registrados'}
        </div>
      ) : (
        <div className="card tblwrap">
          <table className="tbl">
            <thead>
              <tr>
                <th>Usuario</th>
                <th>Correo</th>
                <th>Perfil</th>
                <th>Sede</th>
                <th>Estado</th>
                <th style={{ width: 70 }} />
              </tr>
            </thead>
            <tbody>
              {filas.map((u) => (
                <tr className="prow" key={u.id} data-testid="usuario-fila">
                  <td>
                    <div className="cli-row">
                      <div className="cav">{u.iniciales}</div>
                      <div>
                        <div className="cli-nm" data-testid="usuario-nombre">{u.nombre}</div>
                        <div className="cli-doc">{u.nombre_usuario}</div>
                      </div>
                    </div>
                  </td>
                  <td>{u.correo}</td>
                  <td data-testid="usuario-rol">
                    {u.rol}
                    {u.sin_vendedor && (
                      <>
                        {' '}
                        <Link
                          to={`/configuracion/usuarios/nuevo?id=${u.id}`}
                          className="badge st-vencer"
                          aria-label={`Completar el vendedor de ${u.nombre}`}
                          title="No puede emitir pólizas: completa su documento para crear su vendedor"
                          data-testid="usuario-sin-vendedor"
                        >
                          {u.vendedor_id === null ? 'Sin vendedor' : 'Vendedor inactivo'}
                        </Link>
                      </>
                    )}
                  </td>
                  <td data-testid="usuario-sede">{u.sede}</td>
                  <td data-testid="usuario-estado">
                    <StatusBadge label={u.estado} cls={u.activo ? 'st-vigente' : 'st-off'} />
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div className="rowact">
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`Editar ${u.nombre}`}
                        data-testid="usuario-editar"
                        onClick={() => navigate(`/configuracion/usuarios/nuevo?id=${u.id}`)}
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                          <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z" />
                        </svg>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
