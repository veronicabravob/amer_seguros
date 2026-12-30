/** HU-060 CA-5 — Configuración → Plantillas de cobro. */

import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/cobros';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import PlantillasCobroPage from './PlantillasCobroPage';

vi.mock('../../api/cobros', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/cobros')>()),
  listarPlantillas: vi.fn(),
  guardarPlantilla: vi.fn(),
  restaurarPlantilla: vi.fn(),
}));

const CAMPOS = ['cliente', 'valor', 'link'];
const PLANTILLAS: api.PlantillaCobro[] = [
  {
    clave: 'recordatorio',
    nombre: 'Recordatorio de pago',
    descripcion: 'Cuotas por vencer (8 días antes)',
    texto: 'Hola, {cliente}. Valor: {valor}',
    por_omision: true,
    campos: CAMPOS,
  },
  {
    clave: 'riesgo_cancelacion',
    nombre: 'Riesgo de cancelación',
    descripcion: 'Cuotas vencidas: la póliza se cancela 40 días después',
    texto: 'Texto editado por la agencia',
    por_omision: false,
    campos: [...CAMPOS, 'fecha_cancelacion'],
  },
];

function montar(rol = 'Cobros') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol, ['configuracion'])}>
      <MemoryRouter>
        <PlantillasCobroPage />
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.listarPlantillas).mockReset().mockResolvedValue(PLANTILLAS);
  vi.mocked(api.guardarPlantilla).mockReset();
  vi.mocked(api.restaurarPlantilla).mockReset();
});

describe('HU-060 · plantillas de cobro', () => {
  it('muestra cada plantilla con su texto y sus campos', async () => {
    montar();
    expect(await screen.findByTestId('plantilla-texto-recordatorio')).toHaveValue('Hola, {cliente}. Valor: {valor}');
    expect(screen.getByTestId('plantilla-recordatorio')).toHaveTextContent('Recordatorio de pago');
    expect(screen.getByTestId('plantilla-recordatorio')).toHaveTextContent('Texto original');
    expect(screen.getByTestId('plantilla-campo-riesgo_cancelacion-fecha_cancelacion')).toHaveTextContent(
      '{fecha_cancelacion}',
    );
    // «Restaurar» sólo en la que se editó.
    expect(screen.queryByTestId('btn-restaurar-plantilla-recordatorio')).toBeNull();
    expect(screen.getByTestId('btn-restaurar-plantilla-riesgo_cancelacion')).toBeInTheDocument();
    // Sin cambios no hay nada que guardar.
    expect(screen.getByTestId('btn-guardar-plantilla-recordatorio')).toBeDisabled();
  });

  it('inserta un campo donde está el cursor y guarda el texto', async () => {
    vi.mocked(api.guardarPlantilla).mockImplementation(async (_c, texto) => ({
      ...PLANTILLAS[0],
      texto,
      por_omision: false,
    }));
    const usuario = userEvent.setup();
    montar();
    const area = (await screen.findByTestId('plantilla-texto-recordatorio')) as HTMLTextAreaElement;
    area.setSelectionRange(area.value.length, area.value.length);
    await usuario.click(screen.getByTestId('plantilla-campo-recordatorio-link'));
    expect(area).toHaveValue('Hola, {cliente}. Valor: {valor}{link}');

    await usuario.click(screen.getByTestId('btn-guardar-plantilla-recordatorio'));
    expect(api.guardarPlantilla).toHaveBeenCalledWith('recordatorio', 'Hola, {cliente}. Valor: {valor}{link}');
    expect(await screen.findByTestId('plantilla-guardada-recordatorio')).toHaveTextContent('Cambios guardados');
    expect(screen.getByTestId('btn-restaurar-plantilla-recordatorio')).toBeInTheDocument();
  });

  it('un campo que no existe se muestra bajo el texto', async () => {
    vi.mocked(api.guardarPlantilla).mockRejectedValue(
      new ApiError(422, { campo: 'texto', mensaje: 'No existe el campo {placa_2}. Puedes usar: {cliente}' }),
    );
    const usuario = userEvent.setup();
    montar();
    const area = await screen.findByTestId('plantilla-texto-recordatorio');
    fireEvent.change(area, { target: { value: 'Hola {placa_2}' } });
    await usuario.click(screen.getByTestId('btn-guardar-plantilla-recordatorio'));
    expect(await screen.findByTestId('error-plantilla-recordatorio')).toHaveTextContent('No existe el campo {placa_2}');
    expect(area).toHaveAttribute('aria-invalid', 'true');
  });

  it('«Restaurar texto original» vuelve al texto de fábrica', async () => {
    vi.mocked(api.restaurarPlantilla).mockResolvedValue({
      ...PLANTILLAS[1],
      texto: 'Texto de fábrica',
      por_omision: true,
    });
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-restaurar-plantilla-riesgo_cancelacion'));
    expect(api.restaurarPlantilla).toHaveBeenCalledWith('riesgo_cancelacion');
    await waitFor(() =>
      expect(screen.getByTestId('plantilla-texto-riesgo_cancelacion')).toHaveValue('Texto de fábrica'),
    );
    expect(screen.queryByTestId('btn-restaurar-plantilla-riesgo_cancelacion')).toBeNull();
  });

  it('sin cobros.registrar se ven sólo de lectura', async () => {
    montar('Asesor comercial');
    expect(await screen.findByTestId('plantilla-texto-recordatorio')).toHaveAttribute('readonly');
    expect(screen.queryByTestId('btn-guardar-plantilla-recordatorio')).toBeNull();
    expect(screen.queryByTestId('plantilla-campo-recordatorio-link')).toBeNull();
  });

  it('un error al cargar se muestra con reintentar', async () => {
    vi.mocked(api.listarPlantillas).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falla del servidor' }));
    montar();
    expect(await screen.findByTestId('plantillas-error')).toHaveTextContent('Falla del servidor');
  });
});

describe('insertarCampo', () => {
  it('reemplaza la selección por el campo entre llaves', () => {
    expect(api.insertarCampo('Hola X.', 'cliente', 5, 6)).toBe('Hola {cliente}.');
    expect(api.insertarCampo('', 'valor', 0)).toBe('{valor}');
  });
});
