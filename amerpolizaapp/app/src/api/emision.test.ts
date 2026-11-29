/** HU-033 D1 — la periodicidad del pago en el asistente de emisión y en la renovación. */

import { describe, expect, it } from 'vitest';
import { cuerpoDeEmision, formularioDeRenovacion, formularioVacio, PASO_DE_CAMPO, type PropuestaRenovacion } from './emision';

describe('HU-033 · periodicidad en la emisión', () => {
  it('por omisión es Única (contado) y viaja en el cuerpo', () => {
    const f = formularioVacio();
    expect(f.periodicidad).toBe('Unica');
    expect(cuerpoDeEmision({ ...f, periodicidad: 'Mensual' }).periodicidad).toBe('Mensual');
  });

  it('un error de periodicidad lleva al paso de la prima', () => {
    expect(PASO_DE_CAMPO.periodicidad).toBe(3);
  });

  it('la renovación precarga la periodicidad de la póliza de origen', () => {
    const propuesta: PropuestaRenovacion = {
      poliza_id: 7,
      numero: 'AUT-2026',
      disponible: true,
      motivo: '',
      datos: {
        tipo: 'Individual',
        cliente_id: 4,
        cliente_nombre: 'Andina Construcciones SAS',
        aseguradora_id: 1,
        ramo_id: 10,
        riesgo: 'Placa ABC-123',
        tipo_colectivo: '',
        numero_asegurados: null,
        criterio_agrupacion: '',
        polizas_a_agrupar: null,
        fecha_inicio: '2027-01-01',
        fecha_fin: '2028-01-01',
        renovable: true,
        prima_neta: '1000000.00',
        valor_asegurado: '0',
        vendedor_id: 3,
        periodicidad: 'Semestral',
      },
    };
    expect(formularioDeRenovacion(propuesta).periodicidad).toBe('Semestral');
  });
});
