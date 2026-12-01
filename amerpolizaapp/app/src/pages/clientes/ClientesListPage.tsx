import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  TIPOS_CLIENTE,
  claseDeEstado,
  clasesDeTipo,
  iniciales,
  listarBorradores,
  listarClientes,
  paginasVisibles,
  type EstadoCliente,
  type TipoCliente,
} from '../../api/clientes';
import { useConsulta } from '../../api/useConsulta';
import Chips from '../../components/ui/Chips';
import Modal from '../../components/ui/Modal';
import StatusBadge from '../../components/ui/StatusBadge';
import { usePuede } from '../../components/auth/permisos';
import type { Accion } from '../../api/sesion';
import { CLIENTES, textoSeleccion } from '../../data/seleccion';
import BarraAcciones from '../../components/seleccion/BarraAcciones';
import DialogoExportar from '../../components/seleccion/DialogoExportar';
import { AvisoSeleccion, ConfirmarLote, ResultadoLoteModal } from '../../components/seleccion/DialogosLote';
import {
  useAvisoSeleccion,
  useLote,
  useSeleccion,
  type AccionDeLote,
} from '../../components/seleccion/useSeleccion';
import { LIMITE_BUSQUEDA } from '../../data/limites';

type StatusKey = 'all' | EstadoCliente;

const ESTADOS: EstadoCliente[] = ['Cliente', 'Prospecto', 'Inactivo'];

/**
 * Acciones por lote de la barra (HU-024 D6). "Segmentar" y el correo libre no tienen HU: se
 * retiraron del prototipo hasta que la tengan.
 */
const ACCIONES_CLIENTES: (AccionDeLote & { permiso: Accion })[] = [];

function estadoInicial(valor: string | null): StatusKey {
  return ESTADOS.includes(valor as EstadoCliente) ? (valor as EstadoCliente) : 'all';
}

export default function ClientesListPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const puede = usePuede();
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<StatusKey>(() => estadoInicial(params.get('estado')));
  const [tipo, setTipo] = useState<TipoCliente | ''>('');
  const [ciudad, setCiudad] = useState('');
  const [pagina, setPagina] = useState(1);
  const [modalOpen, setModalOpen] = useState(false);
  const [verBorradores, setVerBorradores] = useState(false);
  // Retomar un borrador es terminar un alta: basta `clientes.crear` (HU-020 CA-4).
  const puedeRetomar = puede('clientes.crear');
  // HU-009 CA-6: los borradores no salen en la tabla; se retoman desde aquí.
  const borradores = useConsulta((signal) => listarBorradores(signal), [], { activa: puedeRetomar });
  const pendientes = borradores.datos ?? [];

  const { datos, error, cargando, recargar } = useConsulta(
    (signal) =>
      listarClientes(
        {
          q: search,
          estado: status === 'all' ? undefined : status,
          tipo: tipo || undefined,
          ciudad,
          pagina,
        },
        signal,
      ),
    [search, status, tipo, ciudad, pagina],
  );

  const filas = datos?.resultados ?? [];
  const seleccion = useSeleccion(filas.map((c) => c.id));
  const aviso = useAvisoSeleccion(seleccion.cantidad, seleccion.limpiar);
  const lote = useLote('clientes', () => {
    seleccion.limpiar();
    recargar();
  });
  const acciones = ACCIONES_CLIENTES.filter((a) => puede(a.permiso));
  const nombreDe = (id: number) => filas.find((c) => c.id === id)?.nombre;
  // HU-025: exportar lo filtrado (barra de herramientas) o lo seleccionado (barra de acciones).
  const [exportando, setExportando] = useState<'filtro' | 'seleccion' | null>(null);
  const conteos = datos?.conteos ?? { todos: 0, Cliente: 0, Prospecto: 0, Inactivo: 0 };
  const total = datos?.total ?? 0;
  const totalAgencia = datos?.total_agencia ?? 0;
  const paginas = datos?.paginas ?? 1;
  const paginaActual = datos?.pagina ?? 1;
  const hayFiltros = search.trim() !== '' || status !== 'all' || tipo !== '' || ciudad !== '';

  // Cada cambio de filtro vuelve a la primera página; con selección, avisa antes (RN-1).
  function filtrar(cambio: () => void) {
    aviso.proteger(() => {
      cambio();
      setPagina(1);
    });
  }

  function irAPagina(n: number) {
    aviso.proteger(() => setPagina(n));
  }

  function limpiarFiltros() {
    filtrar(() => {
      setSearch('');
      setStatus('all');
      setTipo('');
      setCiudad('');
    });
  }

  const statusChips = [
    { key: 'all', label: 'Todos', count: conteos.todos, testId: 'chip-todos' },
    { key: 'Cliente', label: 'Clientes', count: conteos.Cliente, testId: 'chip-cliente' },
    { key: 'Prospecto', label: 'Prospectos', count: conteos.Prospecto, testId: 'chip-prospecto' },
    { key: 'Inactivo', label: 'Inactivos', count: conteos.Inactivo, testId: 'chip-inactivo' },
  ];

  function goToForm(tipoCliente: TipoCliente) {
    setModalOpen(false);
    navigate(`/clientes/nuevo?tipo=${tipoCliente}`);
  }

  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Clientes</h1>
          <p className="psub" data-testid="clientes-conteo">
            {total} de {totalAgencia} clientes · {textoSeleccion(seleccion.cantidad, CLIENTES)}
          </p>
        </div>
        {puedeRetomar && pendientes.length > 0 && (
          <button
            className="btn"
            onClick={() => setVerBorradores(true)}
            type="button"
            data-testid="btn-borradores"
            style={{ marginRight: 8 }}
          >
            Borradores ({pendientes.length})
          </button>
        )}
        {puede('clientes.crear') && (
          <button
            className="btn btn-pri"
            onClick={() => setModalOpen(true)}
            type="button"
            data-testid="btn-crear-cliente"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
              <path d="M12 5v14M5 12h14" />
            </svg>
            Crear cliente
          </button>
        )}
      </div>

      <div className="tabs">
        <div className="tab on">Clientes<span className="tab-ct">{totalAgencia}</span></div>
        <div className="tab">Contactos<span className="tab-ct">0</span></div>
      </div>

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 300 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar nombre, documento, email…"
            aria-label="Buscar cliente por nombre, documento o correo"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="cliente-buscador"
            value={search}
            onChange={(e) => {
              const valor = e.target.value;
              filtrar(() => setSearch(valor));
            }}
          />
        </div>
        <Chips chips={statusChips} active={status} onChange={(k) => filtrar(() => setStatus(k as StatusKey))} />
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <select
            className="sel"
            aria-label="Filtrar por tipo de cliente"
            data-testid="cliente-filtro-tipo"
            value={tipo}
            onChange={(e) => {
              const valor = e.target.value as TipoCliente | '';
              filtrar(() => setTipo(valor));
            }}
          >
            <option value="">Todos los tipos</option>
            {TIPOS_CLIENTE.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <select
            className="sel"
            aria-label="Filtrar por ciudad"
            data-testid="cliente-filtro-ciudad"
            value={ciudad}
            onChange={(e) => {
              const valor = e.target.value;
              filtrar(() => setCiudad(valor));
            }}
          >
            <option value="">Todas las ciudades</option>
            {(datos?.ciudades ?? []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <button
            className="btn"
            type="button"
            onClick={() => setExportando('filtro')}
            disabled={datos === null}
            data-testid="btn-exportar"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13" />
            </svg>
            Exportar
          </button>
        </div>
      </div>

      <BarraAcciones
        cantidad={seleccion.cantidad}
        todas={seleccion.todas}
        sustantivo={CLIENTES}
        onLimpiar={seleccion.limpiar}
      >
        <button className="bulkbtn" type="button" data-testid="bulk-accion-exportar" onClick={() => setExportando('seleccion')}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13" />
          </svg>
          Exportar
        </button>
        {acciones.map((a) => (
          <button
            key={a.clave}
            className="bulkbtn"
            type="button"
            data-testid={`bulk-accion-${a.clave}`}
            onClick={() => lote.pedirConfirmacion(a, seleccion.ids())}
          >
            {a.etiqueta}
          </button>
        ))}
      </BarraAcciones>

      {error !== null ? (
        <div className="card empty" data-testid="clientes-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando clientes…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="clientes-vacio">
          {hayFiltros ? 'Ningún cliente cumple los criterios' : 'Aún no hay clientes registrados'}
          {hayFiltros && (
            <div style={{ marginTop: 12 }}>
              <button className="btn btn-sm" type="button" onClick={limpiarFiltros} data-testid="btn-limpiar-filtros">
                Limpiar filtros
              </button>
            </div>
          )}
        </div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th style={{ width: 38 }}>
                    <input
                      type="checkbox"
                      className="ck"
                      aria-label="Seleccionar todos"
                      data-testid="sel-todas"
                      checked={seleccion.todas}
                      onChange={(e) => seleccion.marcarPagina(e.target.checked)}
                    />
                  </th>
                  <th>Cliente</th>
                  <th>Documento</th>
                  <th>Contacto</th>
                  <th>Ciudad</th>
                  <th>Pólizas</th>
                  <th>Estado</th>
                  <th style={{ width: 70 }} />
                </tr>
              </thead>
              <tbody>
                {filas.map((c) => {
                  const clases = clasesDeTipo(c.tipo);
                  const clasesFila = ['prow', seleccion.marcada(c.id) ? 'sel' : '', c.estado === 'Inactivo' ? 'off' : '']
                    .filter(Boolean)
                    .join(' ');
                  return (
                    <tr
                      key={c.id}
                      className={clasesFila}
                      onClick={() => navigate(`/clientes/${c.id}`)}
                      data-testid="cliente-fila"
                    >
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          className="ck"
                          aria-label={`Seleccionar ${c.nombre}`}
                          data-testid="cliente-casilla"
                          checked={seleccion.marcada(c.id)}
                          onChange={() => seleccion.alternar(c.id)}
                        />
                      </td>
                      <td>
                        <div className="cli-row">
                          <div className={`cav ${clases.avatar}`} data-testid="cliente-avatar">{iniciales(c.nombre)}</div>
                          <div>
                            <div className="cli-nm" data-testid="cliente-nombre">{c.nombre}</div>
                            <div style={{ marginTop: 3 }}>
                              <span className={`tp ${clases.etiqueta}`} data-testid="cliente-tipo">{clases.texto}</span>
                            </div>
                          </div>
                        </div>
                      </td>
                      <td>
                        <div className="cli-nm mono" data-testid="cliente-documento">{c.documento}</div>
                        <div className="cli-doc">{c.tipo_documento}</div>
                      </td>
                      <td>
                        <div>{c.telefono}</div>
                        <div className="cli-doc">{c.correo || '—'}</div>
                      </td>
                      <td data-testid="cliente-ciudad">{c.ciudad}</td>
                      <td>
                        <span className="pz-count" data-testid="cliente-polizas">{c.polizas}</span>
                      </td>
                      <td data-testid="cliente-estado">
                        <StatusBadge label={c.estado} cls={claseDeEstado(c.estado)} />
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <div className="rowact">
                          <button
                            className="actbtn"
                            onClick={() => navigate(`/clientes/${c.id}`)}
                            type="button"
                            aria-label={`Ver ${c.nombre}`}
                            data-testid="cliente-ver"
                          >
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                              <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                              <circle cx="12" cy="12" r="3" />
                            </svg>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="pager">
            <span>Mostrando {filas.length} de {total} clientes</span>
            <div className="pg-btns">
              <button
                className="pgb"
                type="button"
                aria-label="Página anterior"
                disabled={paginaActual <= 1}
                onClick={() => irAPagina(paginaActual - 1)}
              >
                ‹
              </button>
              {paginasVisibles(paginaActual, paginas).map((n) => (
                <button
                  key={n}
                  className={`pgb${n === paginaActual ? ' on' : ''}`}
                  type="button"
                  onClick={() => irAPagina(n)}
                >
                  {n}
                </button>
              ))}
              <button
                className="pgb"
                type="button"
                aria-label="Página siguiente"
                data-testid="clientes-pagina-siguiente"
                disabled={paginaActual >= paginas}
                onClick={() => irAPagina(paginaActual + 1)}
              >
                ›
              </button>
            </div>
          </div>
        </>
      )}

      {aviso.abierto && (
        <AvisoSeleccion
          cantidad={seleccion.cantidad}
          sustantivo={CLIENTES}
          onSeguir={aviso.seguir}
          onConservar={aviso.conservar}
        />
      )}
      {lote.accion !== null && (
        <ConfirmarLote
          accion={lote.accion}
          cantidad={lote.cantidad}
          sustantivo={CLIENTES}
          enviando={lote.enviando}
          error={lote.error}
          onConfirmar={lote.confirmar}
          onCancelar={lote.cancelar}
        />
      )}
      {exportando !== null && (
        <DialogoExportar
          modulo="clientes"
          sustantivo={CLIENTES}
          cantidad={exportando === 'seleccion' ? seleccion.cantidad : total}
          ids={exportando === 'seleccion' ? seleccion.ids() : undefined}
          filtros={{
            q: search,
            estado: status === 'all' ? undefined : status,
            tipo: tipo || undefined,
            ciudad: ciudad || undefined,
          }}
          conRango
          onCerrar={() => setExportando(null)}
        />
      )}
      {lote.resultado !== null && (
        <ResultadoLoteModal
          resultado={lote.resultado}
          sustantivo={CLIENTES}
          nombreDe={nombreDe}
          onCerrar={lote.cerrarResultado}
        />
      )}

      {verBorradores && (
        <Modal title="Borradores pendientes" onClose={() => setVerBorradores(false)}>
          {pendientes.map((b) => (
            <div
              className="ctype"
              key={b.id}
              onClick={() => navigate(`/clientes/nuevo?borrador=${b.id}`)}
              data-testid="borrador-fila"
            >
              <div className={`cav ${clasesDeTipo(b.tipo).avatar}`}>{iniciales(b.nombre) || '?'}</div>
              <div>
                <div className="ctype-t">{b.nombre || 'Sin nombre'}</div>
                <div className="ctype-d">
                  {b.tipo}
                  {b.documento ? ` · ${b.documento}` : ''}
                </div>
              </div>
            </div>
          ))}
        </Modal>
      )}

      {modalOpen && (
        <Modal title="Crear cliente" onClose={() => setModalOpen(false)}>
          <div className="ctype" onClick={() => goToForm('Persona')} data-testid="tipo-cliente-persona">
            <div className="ctype-ic">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1" />
              </svg>
            </div>
            <div>
              <div className="ctype-t">Cliente persona</div>
              <div className="ctype-d">Persona natural con cédula</div>
            </div>
          </div>
          <div className="ctype" onClick={() => goToForm('Empresa')} data-testid="tipo-cliente-empresa">
            <div className="ctype-ic">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 21h18M5 21V7l7-4 7 4v14M9 9h.01M15 9h.01M9 13h.01M15 13h.01" />
              </svg>
            </div>
            <div>
              <div className="ctype-t">Cliente empresa</div>
              <div className="ctype-d">Persona jurídica con NIT</div>
            </div>
          </div>
          <div className="ctype" onClick={() => goToForm('Consorcio')} data-testid="tipo-cliente-consorcio">
            <div className="ctype-ic">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
              </svg>
            </div>
            <div>
              <div className="ctype-t">Cliente consorcio</div>
              <div className="ctype-d">Unión temporal o consorcio</div>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}
