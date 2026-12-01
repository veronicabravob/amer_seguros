/** HU-019 — funciones puras de la gestión de cuentas. */

import { describe, expect, it } from 'vitest';
import {
  cuerpoDe,
  formularioDe,
  MENSAJE_CONFIRMACION,
  MENSAJE_OBLIGATORIO,
  USUARIO_VACIO,
  validarUsuario,
  type UsuarioApi,
  type UsuarioFormulario,
} from './usuarios';

const COMPLETO: UsuarioFormulario = {
  nombre: ' Laura Gómez ',
  correo: ' laura@amerseguros.com ',
  nombre_usuario: 'lgomez',
  telefono: '',
  rol: 'Asesor comercial',
  sede_id: '2',
  password: 'Clave2026',
  password_confirmacion: 'Clave2026',
  vendedor_tipo_documento: 'C.C.',
  vendedor_documento: '1000200300',
};

describe('validarUsuario', () => {
  it('HU-019 · al crear exige nombre, correo, usuario, perfil, sede y contraseña', () => {
    const errores = validarUsuario(USUARIO_VACIO, { creando: true });

    expect(Object.keys(errores).sort()).toEqual(
      ['correo', 'nombre', 'nombre_usuario', 'password', 'rol', 'sede_id'].sort(),
    );
    expect(errores.nombre).toBe(MENSAJE_OBLIGATORIO);
  });

  it('HU-019 · al editar la contraseña es opcional', () => {
    const errores = validarUsuario(
      { ...COMPLETO, password: '', password_confirmacion: '' },
      { creando: false },
    );

    expect(errores).toEqual({});
  });

  it('HU-019 CA-2 · la confirmación distinta marca password_confirmacion', () => {
    const errores = validarUsuario(
      { ...COMPLETO, password_confirmacion: 'Otra2026' },
      { creando: true },
    );

    expect(errores).toEqual({ password_confirmacion: MENSAJE_CONFIRMACION });
  });

  it('HU-019 · en la edición, escribir sólo la confirmación también se valida', () => {
    const errores = validarUsuario(
      { ...COMPLETO, password: '', password_confirmacion: 'x' },
      { creando: false },
    );

    expect(errores.password_confirmacion).toBe(MENSAJE_CONFIRMACION);
  });
});

describe('HU-041 · documento del vendedor del comercial', () => {
  it('es obligatorio para un Asesor comercial sin vendedor', () => {
    const errores = validarUsuario({ ...COMPLETO, vendedor_documento: ' ' }, { creando: true });

    expect(errores).toEqual({ vendedor_documento: MENSAJE_OBLIGATORIO });
  });

  it('no se pide si ya tiene vendedor ni para otros perfiles', () => {
    const sinDocumento = { ...COMPLETO, vendedor_documento: '' };

    expect(validarUsuario(sinDocumento, { creando: false, conVendedor: true })).toEqual({});
    expect(validarUsuario({ ...sinDocumento, rol: 'Cobros' }, { creando: true })).toEqual({});
  });

  it('viaja sólo para el Asesor comercial y si se escribió', () => {
    expect(cuerpoDe(COMPLETO)).toMatchObject({
      vendedor_tipo_documento: 'C.C.',
      vendedor_documento: '1000200300',
    });
    expect(cuerpoDe({ ...COMPLETO, rol: 'Cobros' })).toMatchObject({
      vendedor_tipo_documento: null,
      vendedor_documento: null,
    });
    expect(cuerpoDe({ ...COMPLETO, vendedor_documento: '' }).vendedor_documento).toBeNull();
  });
});

describe('cuerpoDe', () => {
  it('recorta los textos y convierte la sede en número', () => {
    const cuerpo = cuerpoDe(COMPLETO);

    expect(cuerpo).toMatchObject({
      nombre: 'Laura Gómez',
      correo: 'laura@amerseguros.com',
      sede_id: 2,
      password: 'Clave2026',
      password_confirmacion: 'Clave2026',
    });
  });

  it('sin contraseña no la envía (se conserva la actual)', () => {
    const cuerpo = cuerpoDe({ ...COMPLETO, password: '', password_confirmacion: '' });

    expect(cuerpo.password).toBeNull();
    expect(cuerpo.password_confirmacion).toBeNull();
  });
});

describe('formularioDe', () => {
  it('precarga la cuenta sin contraseña y con la sede como texto', () => {
    const usuario: UsuarioApi = {
      id: 7,
      nombre: 'Laura Gómez',
      correo: 'laura@amerseguros.com',
      nombre_usuario: 'lgomez',
      telefono: '3001234567',
      rol: 'Cobros',
      sede_id: 3,
      sede: 'Sogamoso',
      estado: 'Activo',
      activo: true,
      iniciales: 'LG',
      creado_en: '2026-11-10T10:00:00Z',
      vendedor_id: null,
      vendedor: null,
      vendedor_activo: null,
      sin_vendedor: false,
      vendedor_creado: false,
    };

    expect(formularioDe(usuario)).toEqual({
      nombre: 'Laura Gómez',
      correo: 'laura@amerseguros.com',
      nombre_usuario: 'lgomez',
      telefono: '3001234567',
      rol: 'Cobros',
      sede_id: '3',
      password: '',
      password_confirmacion: '',
      vendedor_tipo_documento: 'C.C.',
      vendedor_documento: '',
    });
    expect(formularioDe({ ...usuario, sede_id: null }).sede_id).toBe('');
  });
});
