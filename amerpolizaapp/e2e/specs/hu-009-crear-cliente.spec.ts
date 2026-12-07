/**
 * HU-009 — Crear cliente.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-009-crear-cliente/specs/clientes/spec.md`
 * (sincronizado en `openspec/specs/clientes/spec.md`).
 *
 * Cada prueba crea sus clientes con una cédula aleatoria (fuera del rango de la semilla) y un
 * apellido único, así que pueden correr en cualquier orden.
 */

import { expect, test, type Page } from '@playwright/test';
import { llamarApi } from '../apoyo/catalogos';
import { abrirClientes, cedulaNueva, filaDe, sufijo } from '../apoyo/clientes';
import { CUENTAS, enLaBaseDePruebas } from '../apoyo/sesion';

async function abrirFormulario(page: Page, tipo: 'persona' | 'empresa' | 'consorcio') {
  await abrirClientes(page);
  await page.getByTestId('btn-crear-cliente').click();
  await page.getByTestId(`tipo-cliente-${tipo}`).click();
  await expect(page).toHaveURL(/\/clientes\/nuevo\?tipo=/);
}

async function llenarPersona(page: Page, datos: { apellidos: string; documento: string }) {
  await page.getByTestId('campo-nombres').fill('Marina');
  await page.getByTestId('campo-apellidos').fill(datos.apellidos);
  await page.getByTestId('campo-documento').fill(datos.documento);
  await page.getByTestId('campo-telefono').fill('+57 311 000 0001');
}

function crearConElBoton(page: Page) {
  return Promise.all([
    page.waitForResponse(
      (r) => new URL(r.url()).pathname === '/api/clientes' && r.request().method() === 'POST',
    ),
    page.getByTestId('btn-crear-cliente-form').click(),
  ]).then(([respuesta]) => respuesta);
}

test.describe('Requirement · Elección del tipo de cliente', () => {
  test('@regresion CA-1 · selección de "Cliente empresa"', async ({ page }, testInfo) => {
    await abrirFormulario(page, 'empresa');

    await expect(page.getByTestId('cliente-form-tipo')).toHaveText('Tipo de cliente: Empresa');
    await expect(page.getByTestId('campo-tipo_documento')).toHaveValue('NIT');
    await expect(page.getByTestId('campo-razon_social')).toBeVisible();
    for (const campo of ['nombres', 'apellidos', 'genero', 'fecha_nacimiento', 'estado_civil']) {
      await expect(page.getByTestId(`campo-${campo}`)).toHaveCount(0);
    }
    await page.screenshot({ path: testInfo.outputPath('hu-009-ca1-empresa.png'), fullPage: true });
  });
});

test.describe('Requirement · Alta de cliente con datos mínimos', () => {
  test('@regresion CA-2 · datos mínimos completos y retorno al listado', async ({
    page,
  }, testInfo) => {
    await abrirFormulario(page, 'persona');
    const apellidos = `Alta ${sufijo()}`;

    await llenarPersona(page, { apellidos, documento: cedulaNueva() });
    const respuesta = await crearConElBoton(page);

    expect(respuesta.status()).toBe(201);
    expect((await respuesta.json()).estado).toBe('Prospecto');
    await expect(page).toHaveURL(/\/clientes\?estado=Prospecto$/);
    await expect(page.getByTestId('chip-prospecto')).toHaveClass(/\bon\b/);
    const primera = page.getByTestId('cliente-fila').first();
    await expect(primera.getByTestId('cliente-nombre')).toHaveText(`Marina ${apellidos}`);
    await expect(primera.getByTestId('cliente-estado')).toHaveText('Prospecto');
    await page.screenshot({ path: testInfo.outputPath('hu-009-ca2-alta.png'), fullPage: true });
  });

  test('@regresion D3 · faltan datos mínimos', async ({ page }) => {
    await abrirFormulario(page, 'consorcio');

    await page.getByTestId('btn-crear-cliente-form').click();

    await expect(page.getByTestId('error-razon_social')).toHaveText('Este campo es obligatorio');
    await expect(page.getByTestId('error-documento')).toBeVisible();
    await expect(page.getByTestId('error-telefono')).toBeVisible();
    await expect(page).toHaveURL(/\/clientes\/nuevo/);
  });

  test('@regresion RN-4 · valores patrimoniales negativos', async ({ page }) => {
    await abrirClientes(page);

    const { estado, cuerpo } = await llamarApi<{ codigo: string }>(page, 'POST', '/clientes', {
      tipo: 'Persona',
      documento: cedulaNueva(),
      nombres: 'Marina',
      apellidos: `Negativa ${sufijo()}`,
      telefono: '311',
      patrimonio: '-1000',
    });

    expect(estado).toBe(422);
    expect(cuerpo.codigo).toBe('entrada_invalida');
  });
});

test.describe('Requirement · Documento obligatorio y único', () => {
  test('@regresion CA-3 · documento vacío o ya registrado', async ({ page }, testInfo) => {
    await abrirFormulario(page, 'persona');
    await llenarPersona(page, { apellidos: `Repetido ${sufijo()}`, documento: '' });

    await page.getByTestId('btn-crear-cliente-form').click();
    await expect(page.getByTestId('error-documento')).toHaveText('Este campo es obligatorio');

    // 79.512.334 es de Alberto Guzmán (semilla): se escribe sin puntos.
    await page.getByTestId('campo-documento').fill('79512334');
    await page.getByTestId('campo-telefono').focus();
    await expect(page.getByTestId('error-documento')).toHaveText(
      'Ya existe un cliente con este documento',
    );
    const respuesta = await crearConElBoton(page);
    expect(respuesta.status()).toBe(409);
    await expect(page.getByTestId('error-documento')).toHaveText(
      'Ya existe un cliente con este documento',
    );
    await expect(page).toHaveURL(/\/clientes\/nuevo/);
    await page.screenshot({ path: testInfo.outputPath('hu-009-ca3-documento.png'), fullPage: true });
  });

  test('@regresion RN-1 · consulta de disponibilidad del documento', async ({ page }) => {
    await abrirClientes(page);

    const { estado, cuerpo } = await llamarApi<{ disponible: boolean; mensaje: string }>(
      page,
      'GET',
      '/clientes/validar-documento?tipo_documento=NIT&doc=8004512232',
    );

    expect(estado).toBe(200);
    expect(cuerpo).toMatchObject({
      disponible: false,
      mensaje: 'Ya existe un cliente con este documento',
    });
  });
});

test.describe('Requirement · Correo válido', () => {
  test('@regresion CA-4 · formato de correo inválido', async ({ page }) => {
    await abrirFormulario(page, 'persona');
    await llenarPersona(page, { apellidos: `Correo ${sufijo()}`, documento: cedulaNueva() });
    await page.getByTestId('campo-correo').fill('sin-arroba');
    let enviado = false;
    page.on('request', (r) => {
      if (new URL(r.url()).pathname === '/api/clientes' && r.method() === 'POST') enviado = true;
    });

    await page.getByTestId('btn-crear-cliente-form').click();

    await expect(page.getByTestId('error-correo')).toBeVisible();
    await expect(page.getByTestId('campo-correo')).toHaveAttribute('aria-invalid', 'true');
    expect(enviado).toBe(false);
  });
});

test.describe('Requirement · Autorización de tratamiento de datos', () => {
  test('@regresion CA-5 · marca activada con fecha y usuario', async ({ page }) => {
    await abrirFormulario(page, 'persona');
    const documento = cedulaNueva();
    await llenarPersona(page, { apellidos: `Autoriza ${sufijo()}`, documento });

    await page.getByRole('switch', { name: 'Autoriza tratamiento de datos' }).click();
    await expect(page.getByTestId('autoriza-datos-info')).toContainText('fecha y el usuario');
    const respuesta = await crearConElBoton(page);

    const cuerpo = await respuesta.json();
    expect(respuesta.status()).toBe(201);
    expect(cuerpo.autoriza_datos).toBe(true);
    expect(cuerpo.autoriza_datos_por).toBe(CUENTAS.tecnico.nombre);
    expect(Date.now() - Date.parse(cuerpo.autoriza_datos_en)).toBeLessThan(5 * 60_000);
  });

  test('@regresion RN-3 · sin autorización no se notifica', () => {
    const salida = enLaBaseDePruebas(
      [
        'from django.db import transaction',
        'from apps.clientes import services',
        'from apps.clientes.models import Cliente',
        'with transaction.atomic():',
        '    c = Cliente.objects.create(tipo="Persona", tipo_documento="Pasaporte",' +
          ' documento="E2ERN3", nombres="Sin", apellidos="Autorizacion",' +
          ' autoriza_datos=False, notif_poliza_por_vencer=True)',
        '    sin = services.puede_notificar(c, "notif_poliza_por_vencer")',
        '    c.autoriza_datos = True',
        '    con = services.puede_notificar(c, "notif_poliza_por_vencer")',
        '    transaction.set_rollback(True)',
        'print(f"sin={sin} con={con}")',
      ].join('\n'),
    );

    expect(salida).toBe('sin=False con=True');
  });
});

test.describe('Requirement · Transición automática a Cliente', () => {
  test('@regresion RN-2 · primera póliza vigente de un prospecto', () => {
    // La emisión de pólizas llega con HU-014: se invoca el servicio único de la regla.
    const salida = enLaBaseDePruebas(
      [
        'from django.db import transaction',
        'from apps.clientes import services',
        'from apps.clientes.models import Cliente',
        'from apps.core.models import Bitacora',
        'with transaction.atomic():',
        '    c = Cliente.objects.create(tipo="Persona", tipo_documento="Pasaporte",' +
          ' documento="E2ERN2", nombres="Primera", apellidos="Poliza")',
        '    cambio = services.marcar_cliente_por_poliza_vigente(None, c)',
        '    c.refresh_from_db()',
        '    evento = Bitacora.objects.filter(entidad_id=str(c.pk),' +
          ' accion="cambiar_estado").exists()',
        '    transaction.set_rollback(True)',
        'print(f"{cambio} {c.estado} {evento}")',
      ].join('\n'),
    );

    expect(salida).toBe('True Cliente True');
  });
});

test.describe('Requirement · Guardado como borrador', () => {
  test('@regresion CA-6 · campos mínimos incompletos', async ({ page }, testInfo) => {
    await abrirFormulario(page, 'persona');
    const apellidos = `Borrador ${sufijo()}`;
    await page.getByTestId('campo-nombres').fill('Marina');
    await page.getByTestId('campo-apellidos').fill(apellidos);

    await page.getByTestId('btn-guardar-borrador').click();

    await expect(page).toHaveURL(/\/clientes$/);
    await page.getByTestId('cliente-buscador').fill(apellidos);
    await expect(page.getByTestId('clientes-vacio')).toBeVisible();
    await page.getByTestId('btn-borradores').click();
    const borrador = page.getByTestId('borrador-fila').filter({ hasText: apellidos });
    await expect(borrador).toHaveCount(1);
    await page.screenshot({ path: testInfo.outputPath('hu-009-ca6-borradores.png'), fullPage: true });

    await borrador.click();
    await expect(page.getByTestId('campo-apellidos')).toHaveValue(apellidos);
    await page.getByTestId('campo-documento').fill(cedulaNueva());
    await page.getByTestId('campo-telefono').fill('+57 311 000 0002');
    const respuesta = await Promise.all([
      page.waitForResponse(
        (r) => /\/api\/clientes\/borradores\/\d+$/.test(r.url()) && r.request().method() === 'PUT',
      ),
      page.getByTestId('btn-crear-cliente-form').click(),
    ]).then(([r]) => r);

    expect(respuesta.status()).toBe(200);
    await expect(page).toHaveURL(/\/clientes\?estado=Prospecto$/);
    await expect(filaDe(page, `Marina ${apellidos}`)).toHaveCount(1);
  });
});

test.describe('Requirement · Cancelación con cambios', () => {
  test('@regresion CA-7 · confirmación antes de descartar', async ({ page }, testInfo) => {
    await abrirFormulario(page, 'persona');
    await page.getByTestId('campo-nombres').fill('Sin guardar');

    await page.getByTestId('btn-cancelar-cliente').click();

    await expect(page.getByTestId('modal-descartar')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-009-ca7-cancelar.png'), fullPage: true });
    await page.getByTestId('btn-seguir-editando').click();
    await expect(page.getByTestId('modal-descartar')).toHaveCount(0);
    await expect(page.getByTestId('campo-nombres')).toHaveValue('Sin guardar');

    await page.getByTestId('btn-cancelar-cliente').click();
    await page.getByTestId('btn-descartar-cambios').click();
    await expect(page).toHaveURL(/\/clientes$/);
  });
});
