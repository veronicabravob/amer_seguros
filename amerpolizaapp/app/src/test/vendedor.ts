/** Vendedor de ejemplo para las pruebas (HU-017). Datos ficticios. */

import type { VendedorApi } from '../api/vendedores';

export const VENDEDOR: VendedorApi = {
  id: 7,
  nombre: 'Jair Suescún',
  tipo_persona: 'Natural',
  tipo_documento: 'C.C.',
  documento: '1.192.100.205',
  celular: '',
  correo: '',
  cuenta_bancaria: '',
  sede_id: 2,
  sede: 'Tunja',
  usuario_id: 4,
  usuario: 'Carlos Rincón',
  pct_comision: '10.00',
  base_comision: 'agencia_sin_deducciones',
  base_comision_texto: 'Comisión agencia sin deducciones',
  pct_iva: '19.00',
  pct_retencion: '0.00',
  pct_retencion_ica: '0.00',
  es_agencia: false,
  comisiones_por_anio: true,
  comisiones_anuales: [
    { anio: 1, pct: '12.00' },
    { anio: 2, pct: '8.00' },
  ],
  activo: true,
  creado_en: '2026-11-27T10:00:00Z',
};
