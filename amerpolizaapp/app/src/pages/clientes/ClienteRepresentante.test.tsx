/** HU-043 — representante legal de la empresa: formulario, ficha y validaciones (datos ficticios). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../../api/clientes';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import ClienteDetailPage from './ClienteDetailPage';
import ClienteFormPage from './ClienteFormPage';

vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  crearCliente: vi.fn(),
  editarCliente: vi.fn(),
  validarDocumento: vi.fn(),
  posiblesDuplicados: vi.fn(),
  obtenerCliente: vi.fn(),
  polizasDelCliente: vi.fn(),
  actividadDelCliente: vi.fn(),
}));

function empresa(extra: Partial<api.ClienteFicha> = {}): api.ClienteFicha {
  return {
    ...api.clienteVacio('Empresa'),
    id: 7,
    tipo: 'Empresa',
    nombre: 'Ficticia Ingeniería SAS',
    razon_social: 'Ficticia Ingeniería SAS',
    documento: '900.123.456-8',
    telefono: '+57 608 000 0001',
    fecha_nacimiento: null,
    ingreso_mensual: null,
    patrimonio: null,
    representante_nombre: 'Laura Inventada Gómez',
    representante_tipo_documento: 'C.C.',
    representante_documento: '52.111.222',
    representante_fecha_nacimiento: '1980-05-17',
    autoriza_datos_en: null,
    autoriza_datos_por: null,
    estado: 'Prospecto',
    es_borrador: false,
    creado_en: '2026-11-10T10:00:00-05:00',
    actualizado_en: '2026-11-10T10:00:00-05:00',
    polizas: 0,
    ...extra,
  };
}

function montar(ruta: string) {
  return render(
    <ConSesion usuario={usuarioDePrueba('Asesor comercial')}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/clientes/nuevo" element={<ClienteFormPage />} />
          <Route path="/clientes/:id/editar" element={<ClienteFormPage />} />
          <Route path="/clientes/:id" element={<ClienteDetailPage />} />
          <Route path="/clientes" element={<div>listado</div>} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

async function llenarEmpresa() {
  await userEvent.type(screen.getByTestId('campo-razon_social'), 'Ficticia Ingeniería SAS');
  await userEvent.type(screen.getByTestId('campo-documento'), '900.123.456-8');
  await userEvent.type(screen.getByTestId('campo-telefono'), '+57 608 000 0001');
}

beforeEach(() => {
  vi.mocked(api.crearCliente).mockReset().mockResolvedValue({ id: 7 } as api.ClienteApi);
  vi.mocked(api.editarCliente).mockReset().mockResolvedValue(empresa());
  vi.mocked(api.validarDocumento)
    .mockReset()
    .mockResolvedValue({ disponible: true, documento: '900.123.456-8', mensaje: '' });
  vi.mocked(api.posiblesDuplicados).mockReset().mockResolvedValue([]);
  vi.mocked(api.obtenerCliente).mockReset().mockResolvedValue(empresa());
  vi.mocked(api.polizasDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(api.actividadDelCliente).mockReset().mockResolvedValue([]);
});

describe('HU-043 · validaciones del representante', () => {
  const base = { ...api.clienteVacio('Empresa'), razon_social: 'X SAS', documento: '1', telefono: '1' };

  it('edadEn cuenta los años cumplidos, también el 29 de febrero', () => {
    expect(api.edadEn('1980-05-17', '2026-05-16')).toBe(45);
    expect(api.edadEn('1980-05-17', '2026-05-17')).toBe(46);
    expect(api.edadEn('2004-02-29', '2022-02-28')).toBe(17);
    expect(api.edadEn('2004-02-29', '2022-03-01')).toBe(18);
    expect(api.edadEn('', '2022-03-01')).toBeNull();
  });

  it('fecha futura, menor de edad y nombre faltante', () => {
    const hoy = '2026-11-30';
    expect(
      api.validarCliente('Empresa', { ...base, representante_nombre: 'A', representante_fecha_nacimiento: '2026-12-01' }, false, hoy),
    ).toEqual({ representante_fecha_nacimiento: api.MENSAJE_FECHA_FUTURA });
    expect(
      api.validarCliente('Empresa', { ...base, representante_nombre: 'A', representante_fecha_nacimiento: '2008-12-01' }, false, hoy),
    ).toEqual({ representante_fecha_nacimiento: api.MENSAJE_MENOR_DE_EDAD });
    expect(api.validarCliente('Empresa', { ...base, representante_fecha_nacimiento: '2008-11-30' }, false, hoy)).toEqual({
      representante_nombre: api.MENSAJE_REPRESENTANTE_NOMBRE,
    });
    // Un borrador no exige el nombre; a una persona no se le valida.
    expect(api.validarCliente('Empresa', { ...base, representante_documento: '52111222' }, true, hoy)).toEqual({});
    expect(
      api.validarCliente(
        'Persona',
        { ...api.clienteVacio('Persona'), nombres: 'A', apellidos: 'B', documento: '1', telefono: '1', representante_fecha_nacimiento: '2026-12-01' },
        false,
        hoy,
      ),
    ).toEqual({});
  });

  it('el cuerpo envía la fecha vacía como null y la entrada propone C.C.', () => {
    expect(api.cuerpoDe(base).representante_fecha_nacimiento).toBeNull();
    expect(api.entradaDe(empresa({ representante_tipo_documento: '', representante_documento: '' })).representante_tipo_documento).toBe(
      'C.C.',
    );
    expect(api.entradaDe(empresa({ representante_fecha_nacimiento: null })).representante_fecha_nacimiento).toBe('');
  });

  it('la actividad nombra los campos del representante', () => {
    expect(api.ETIQUETA_CAMPO.representante_nombre).toBe('Representante legal');
  });
});

describe('HU-043 · formulario', () => {
  it('empresa y consorcio muestran la sección con C.C. por omisión y sin NIT', () => {
    montar('/clientes/nuevo?tipo=Empresa');

    expect(screen.getByTestId('seccion-representante')).toBeInTheDocument();
    const tipo = screen.getByTestId('campo-representante_tipo_documento');
    expect(tipo).toHaveValue('C.C.');
    expect([...(tipo as HTMLSelectElement).options].map((o) => o.value)).toEqual(['C.C.', 'C.E.', 'Pasaporte']);
    expect(screen.getByTestId('campo-representante_fecha_nacimiento')).toHaveAttribute('max');
  });

  it('consorcio también la muestra', () => {
    montar('/clientes/nuevo?tipo=Consorcio');

    expect(screen.getByTestId('seccion-representante')).toBeInTheDocument();
  });

  it('persona no la muestra', () => {
    montar('/clientes/nuevo?tipo=Persona');

    expect(screen.queryByTestId('seccion-representante')).toBeNull();
    expect(screen.queryByTestId('campo-representante_nombre')).toBeNull();
  });

  it('crea la empresa con su representante', async () => {
    montar('/clientes/nuevo?tipo=Empresa');
    await llenarEmpresa();
    await userEvent.type(screen.getByTestId('campo-representante_nombre'), 'Laura Inventada Gómez');
    await userEvent.type(screen.getByTestId('campo-representante_documento'), '52111222');
    await userEvent.type(screen.getByTestId('campo-representante_fecha_nacimiento'), '1980-05-17');

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    await waitFor(() => expect(api.crearCliente).toHaveBeenCalled());
    const [tipo, valores] = vi.mocked(api.crearCliente).mock.calls[0];
    expect(tipo).toBe('Empresa');
    expect(valores).toMatchObject({
      representante_nombre: 'Laura Inventada Gómez',
      representante_tipo_documento: 'C.C.',
      representante_documento: '52111222',
      representante_fecha_nacimiento: '1980-05-17',
    });
  }, 20_000);

  it('documento sin nombre: lo pide sin llamar al API', async () => {
    montar('/clientes/nuevo?tipo=Empresa');
    await llenarEmpresa();
    await userEvent.type(screen.getByTestId('campo-representante_documento'), '52111222');

    await userEvent.click(screen.getByTestId('btn-crear-cliente-form'));

    expect(await screen.findByTestId('error-representante_nombre')).toHaveTextContent(api.MENSAJE_REPRESENTANTE_NOMBRE);
    expect(api.crearCliente).not.toHaveBeenCalled();
  }, 20_000);

  it('la edición carga el representante guardado', async () => {
    montar('/clientes/7/editar');

    expect(await screen.findByTestId('campo-representante_nombre')).toHaveValue('Laura Inventada Gómez');
    expect(screen.getByTestId('campo-representante_documento')).toHaveValue('52.111.222');
    expect(screen.getByTestId('campo-representante_fecha_nacimiento')).toHaveValue('1980-05-17');
  });
});

describe('HU-043 · ficha', () => {
  it('muestra el representante con su documento y su edad', async () => {
    montar('/clientes/7');

    expect(await screen.findByTestId('ficha-representante-nombre')).toHaveTextContent('Laura Inventada Gómez');
    expect(screen.getByTestId('ficha-representante-documento')).toHaveTextContent('C.C. 52.111.222');
    expect(screen.getByTestId('ficha-representante-nacimiento')).toHaveTextContent(/17\/05\/1980 · \d+ años/);
  });

  it('sin representante lo dice', async () => {
    vi.mocked(api.obtenerCliente).mockResolvedValue(
      empresa({ representante_nombre: '', representante_tipo_documento: '', representante_documento: '', representante_fecha_nacimiento: null }),
    );
    montar('/clientes/7');

    expect(await screen.findByTestId('representante-vacio')).toHaveTextContent('Sin representante legal registrado');
  });

  it('una persona no tiene bloque de representante', async () => {
    vi.mocked(api.obtenerCliente).mockResolvedValue(
      empresa({ ...api.clienteVacio('Persona'), tipo: 'Persona', nombre: 'Ana Prueba', representante_fecha_nacimiento: null }),
    );
    montar('/clientes/7');

    await screen.findByTestId('ficha-nombre');
    expect(screen.queryByTestId('bloque-representante')).toBeNull();
  });
});
