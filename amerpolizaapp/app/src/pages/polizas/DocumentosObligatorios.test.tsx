import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { DocumentoRequerido } from '../../api/documentos';
import DocumentosObligatorios from './DocumentosObligatorios';

const props = {
  archivos: {},
  errores: {},
  linea: 'Autos/Vehículos',
  cargando: false,
  error: null,
  onElegir: vi.fn(),
  onReintentar: vi.fn(),
};

describe('HU-057 — la cédula del cliente se pide una sola vez', () => {
  it('CA-1 · la cédula entregada con otra póliza del cliente no se pide', () => {
    const requeridos: DocumentoRequerido[] = [
      { tipo: 'poliza', etiqueta: 'Póliza', origen: 'cargar' },
      { tipo: 'cedula', etiqueta: 'Cédula', origen: 'otra_poliza' },
    ];
    render(<DocumentosObligatorios {...props} requeridos={requeridos} />);
    expect(screen.getByTestId('documento-cedula-cumplido')).toHaveTextContent('Ya está en otra póliza del cliente');
    expect(screen.queryByTestId('documento-cedula-cargar')).not.toBeInTheDocument();
    expect(screen.getByTestId('documento-poliza-cargar')).toBeInTheDocument();
  });

  it('CA-1 · la de la ficha sigue diciendo «Ya está en la ficha del cliente»', () => {
    const requeridos: DocumentoRequerido[] = [{ tipo: 'cedula', etiqueta: 'Cédula', origen: 'cliente' }];
    render(<DocumentosObligatorios {...props} requeridos={requeridos} />);
    expect(screen.getByTestId('documento-cedula-cumplido')).toHaveTextContent('Ya está en la ficha del cliente');
  });
});
