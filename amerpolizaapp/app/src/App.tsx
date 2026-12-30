import { Navigate, Route, Routes } from 'react-router-dom';
import AppShell from './components/layout/AppShell';
import RutaProtegida from './components/auth/RutaProtegida';
import RutaConPermiso from './components/auth/RutaConPermiso';
import LoginPage from './pages/auth/LoginPage';
import DashboardPage from './pages/DashboardPage';
import PolizasListPage from './pages/polizas/PolizasListPage';
import PolizaDetailPage from './pages/polizas/PolizaDetailPage';
import PolizaCreatePage from './pages/polizas/PolizaCreatePage';
import PolizaEditPage from './pages/polizas/PolizaEditPage';
import PorCobrarPage from './pages/cobros/PorCobrarPage';
import RecibosCajaPage from './pages/cobros/RecibosCajaPage';
import ReciboPage from './pages/cobros/ReciboPage';
import CuadrePage from './pages/cobros/CuadrePage';
import PorPagarPage from './pages/cobros/PorPagarPage';
import PorPagarAseguradoraPage from './pages/cobros/PorPagarAseguradoraPage';
import GiroPage from './pages/cobros/GiroPage';
import ComisionesPorCobrarPage from './pages/cobros/ComisionesPorCobrarPage';
import ComisionesAseguradoraPage from './pages/cobros/ComisionesAseguradoraPage';
import PagoComisionPage from './pages/cobros/PagoComisionPage';
import ClientesListPage from './pages/clientes/ClientesListPage';
import ClienteFormPage from './pages/clientes/ClienteFormPage';
import ClienteDetailPage from './pages/clientes/ClienteDetailPage';
import ConfigPanelPage from './pages/config/ConfigPanelPage';
import UsuariosListPage from './pages/config/UsuariosListPage';
import UsuarioFormPage from './pages/config/UsuarioFormPage';
import SedesPage from './pages/config/SedesPage';
import VendedoresListPage from './pages/config/VendedoresListPage';
import VendedorFormPage from './pages/config/VendedorFormPage';
import ComisionesPage from './pages/config/ComisionesPage';
import AfiliacionPage from './pages/config/AfiliacionPage';
import AseguradorasListPage from './pages/config/AseguradorasListPage';
import AseguradoraFormPage from './pages/config/AseguradoraFormPage';
import RamosListPage from './pages/config/RamosListPage';
import RamoFormPage from './pages/config/RamoFormPage';
import CoberturasPage from './pages/config/CoberturasPage';
import RamosPrincipalesPage from './pages/config/RamosPrincipalesPage';
import MotivosPage from './pages/config/MotivosPage';
import SiniestrosPage from './pages/config/SiniestrosPage';
import PlantillasCobroPage from './pages/config/PlantillasCobroPage';

function App() {
  return (
    <Routes>
      {/* Única ruta pública de la aplicación (CA-4). */}
      <Route path="login" element={<LoginPage />} />

      <Route element={<RutaProtegida />}>
        <Route element={<AppShell />}>
          {/* HU-002: con sesión, la raíz y cualquier ruta desconocida llevan a /dashboard. */}
          <Route index element={<Navigate to="/dashboard" replace />} />

          {/* Cada sección detrás de su permiso: sin él se responde "No tienes permiso". */}
          <Route path="dashboard" element={<RutaConPermiso seccion="dashboard" />}>
            <Route index element={<DashboardPage />} />
          </Route>

          <Route path="polizas" element={<RutaConPermiso seccion="polizas" />}>
            <Route index element={<PolizasListPage />} />
            <Route element={<RutaConPermiso accion="polizas.crear" />}>
              <Route path="nueva" element={<PolizaCreatePage />} />
            </Route>
            <Route path=":id" element={<PolizaDetailPage />} />
            {/* HU-016: renovar exige poder editar (el backend lo verifica sobre esa póliza). */}
            <Route element={<RutaConPermiso accion="polizas.editar" />}>
              <Route path=":id/renovar" element={<PolizaCreatePage />} />
              {/* HU-056: editar una póliza emitida. */}
              <Route path=":id/editar" element={<PolizaEditPage />} />
            </Route>
          </Route>

          {/* HU-033: módulo Cobros (Por cobrar); HU-034: Recibos y caja; HU-035: Por pagar a aseguradoras; HU-036: Comisiones por cobrar. */}
          <Route path="cobros" element={<RutaConPermiso seccion="cobros" />}>
            <Route index element={<PorCobrarPage />} />
            <Route path="recibos">
              <Route index element={<RecibosCajaPage />} />
              <Route path=":id" element={<ReciboPage />} />
            </Route>
            <Route path="cuadres" element={<RutaConPermiso accion="caja.cuadrar" />}>
              <Route path=":id" element={<CuadrePage />} />
            </Route>
            <Route path="por-pagar" element={<RutaConPermiso accion="giros.registrar" />}>
              <Route index element={<PorPagarPage />} />
              <Route path=":aseguradoraId" element={<PorPagarAseguradoraPage />} />
            </Route>
            <Route path="giros" element={<RutaConPermiso accion="giros.registrar" />}>
              <Route path=":id" element={<GiroPage />} />
            </Route>
            <Route path="comisiones" element={<RutaConPermiso accion="comisiones.cobrar" />}>
              <Route index element={<ComisionesPorCobrarPage />} />
              <Route path=":aseguradoraId" element={<ComisionesAseguradoraPage />} />
            </Route>
            <Route path="pagos-comision" element={<RutaConPermiso accion="comisiones.cobrar" />}>
              <Route path=":id" element={<PagoComisionPage />} />
            </Route>
          </Route>

          <Route path="clientes" element={<RutaConPermiso seccion="clientes" />}>
            <Route index element={<ClientesListPage />} />
            <Route element={<RutaConPermiso accion="clientes.crear" />}>
              <Route path="nuevo" element={<ClienteFormPage />} />
            </Route>
            <Route path=":id" element={<ClienteDetailPage />} />
            <Route element={<RutaConPermiso accion="clientes.editar" />}>
              <Route path=":id/editar" element={<ClienteFormPage />} />
            </Route>
          </Route>

          {/* HU-049: cada tarjeta de Configuración detrás de su acción (la misma que decide si el
              panel la muestra, `ConfigPanelPage`). */}
          <Route path="configuracion" element={<RutaConPermiso seccion="configuracion" />}>
            <Route index element={<ConfigPanelPage />} />
            <Route path="usuarios" element={<RutaConPermiso accion="usuarios.ver" />}>
              <Route index element={<UsuariosListPage />} />
              <Route element={<RutaConPermiso accion="usuarios.gestionar" />}>
                <Route path="nuevo" element={<UsuarioFormPage />} />
              </Route>
            </Route>
            <Route element={<RutaConPermiso accion="sedes.gestionar" />}>
              <Route path="sedes" element={<SedesPage />} />
            </Route>
            <Route path="vendedores" element={<RutaConPermiso accion="vendedores.ver" />}>
              <Route index element={<VendedoresListPage />} />
              <Route element={<RutaConPermiso accion="vendedores.gestionar" />}>
                <Route path="nuevo" element={<VendedorFormPage />} />
              </Route>
            </Route>
            <Route element={<RutaConPermiso accion="comisiones.ver" />}>
              <Route path="comisiones" element={<ComisionesPage />} />
            </Route>
            <Route element={<RutaConPermiso accion="afiliacion.gestionar" />}>
              <Route path="afiliacion" element={<AfiliacionPage />} />
            </Route>
            <Route path="aseguradoras" element={<RutaConPermiso accion="aseguradoras.gestionar" />}>
              <Route index element={<AseguradorasListPage />} />
              <Route path="nueva" element={<AseguradoraFormPage />} />
            </Route>
            <Route element={<RutaConPermiso accion="ramos.gestionar" />}>
              <Route path="ramos">
                <Route index element={<RamosListPage />} />
                <Route path="nuevo" element={<RamoFormPage />} />
              </Route>
              <Route path="ramos-principales" element={<RamosPrincipalesPage />} />
            </Route>
            <Route path="plantillas-cobro" element={<PlantillasCobroPage />} />
            <Route element={<RutaConPermiso accion="parametros.gestionar" />}>
              <Route path="coberturas" element={<CoberturasPage />} />
              <Route path="motivos" element={<MotivosPage />} />
              <Route path="siniestros" element={<SiniestrosPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}

export default App;
