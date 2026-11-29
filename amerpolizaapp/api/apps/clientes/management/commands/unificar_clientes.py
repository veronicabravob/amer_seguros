"""`python manage.py unificar_clientes` (HU-040): une clientes duplicados o sugiere cuáles lo son.

    unificar_clientes --conservar <id> --absorber <id> [<id>...] [--documento <doc>]
                      [--tipo-documento C.C.] [--aplicar] [--usuario <correo>]
    unificar_clientes --sugerir

Sin `--aplicar` es una **simulación** (todo corre en una transacción que se revierte). Las reglas
y lo que hace están en `apps/clientes/unificacion.py`. `--sugerir` es de sólo lectura: lista los
grupos de clientes con el mismo nombre, la evidencia de que son el mismo y el comando sugerido.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.clientes.sugerencias import AMBIGUO, CLARO, HOMONIMOS, sugerir
from apps.clientes.unificacion import Rechazo, unificar
from apps.importacion.management.commands.importar_excel import Command as ImportarExcel

TITULOS = {
    CLARO: "Duplicados claros (se sugiere unificar)",
    AMBIGUO: "Ambiguos (que lo decida una persona)",
    HOMONIMOS: "Homónimos con documentos distintos (no se unen)",
}


class Command(BaseCommand):
    help = (
        "Une clientes duplicados (simulación por omisión; --aplicar guarda) o, con --sugerir, "
        "lista los que parecen repetidos."
    )

    def add_arguments(self, parser):
        parser.add_argument("--conservar", type=int, help="Id del cliente que se conserva.")
        parser.add_argument(
            "--absorber", type=int, nargs="+", default=[], help="Ids de los que se absorben."
        )
        parser.add_argument("--documento", help="Documento confirmado del que se conserva.")
        parser.add_argument(
            "--tipo-documento",
            help="Tipo del documento confirmado (por omisión, el del que se conserva).",
        )
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los cambios (sin esto, simula)."
        )
        parser.add_argument(
            "--usuario",
            help="Correo de la cuenta que queda como autora (por omisión, el primer "
            "Administrador activo).",
        )
        parser.add_argument(
            "--sugerir", action="store_true", help="Sólo lista los posibles duplicados."
        )

    def handle(self, *args, **op):
        if op["sugerir"]:
            return self._sugerir()
        if not op["conservar"] or not op["absorber"]:
            raise CommandError("Indica --conservar <id> y --absorber <id> [<id>...] (o --sugerir).")
        usuario = ImportarExcel()._usuario(op.get("usuario"))
        try:
            r = unificar(
                op["conservar"],
                op["absorber"],
                usuario,
                documento=op.get("documento"),
                tipo_documento=op.get("tipo_documento"),
                aplicar=op["aplicar"],
            )
        except Rechazo as error:
            raise CommandError(str(error)) from error

        modo = "APLICADA" if r.aplicado else "SIMULACIÓN (nada se guardó)"
        c = r.conservado
        self.stdout.write(self.style.MIGRATE_HEADING(f"Unificar clientes — {modo}"))
        self.stdout.write(f"  se conserva: #{c.pk} {c.nombre} ({c.documento or 'sin documento'})")
        for a in r.absorbidos:
            self.stdout.write(f"  se absorbe: #{a['id']} ({a['documento'] or 'sin documento'})")
        for pk in r.ausentes:
            self.stdout.write(
                self.style.WARNING(f"  #{pk} ya no existe (¿ya se unificó?): se omite")
            )
        for relacion, n in r.movidos.items():
            self.stdout.write(f"  movidos: {relacion}: {n}")
        for campo, valor in r.completados.items():
            self.stdout.write(f"  completado: {campo} = {valor}")
        for linea in r.observaciones:
            self.stdout.write(f"  a observaciones: {linea}")
        if r.documento:
            antes, despues = r.documento
            self.stdout.write(f"  documento: «{antes or 'sin documento'}» → «{despues}»")
        if not r.absorbidos and not r.documento:
            self.stdout.write(self.style.SUCCESS("Nada que unificar."))
            return
        self.stdout.write(self.style.SUCCESS("Listo."))
        if not r.aplicado:
            self.stdout.write("Vuelve a correrlo con --aplicar para guardar.")

    def _sugerir(self):
        grupos, con_sobrante = sugerir()
        self.stdout.write(self.style.MIGRATE_HEADING("Posibles clientes duplicados (sólo lectura)"))
        for clase, titulo in TITULOS.items():
            del_tipo = [g for g in grupos if g.clase == clase]
            self.stdout.write(self.style.MIGRATE_LABEL(f"{titulo}: {len(del_tipo)} grupos"))
            for g in del_tipo:
                miembros = ", ".join(
                    f"#{c.pk} {c.tipo_documento} {c.documento or '—'} tel {c.telefono or '—'}"
                    for c in g.clientes
                )
                evidencia = ", ".join(g.evidencias) or "sin evidencia"
                self.stdout.write(f"  {g.clientes[0].nombre}: {miembros}")
                self.stdout.write(f"    evidencia: {evidencia}")
                if g.motivo:
                    self.stdout.write(f"    ojo: {g.motivo}")
                if clase == CLARO:
                    self.stdout.write(f"    → {g.comando}")
        self.stdout.write(
            self.style.MIGRATE_LABEL(f"Nombres con puntuación sobrante: {len(con_sobrante)}")
        )
        for c in con_sobrante:
            self.stdout.write(f"  #{c.pk} «{c.nombre}»")
        resumen = {clase: sum(1 for g in grupos if g.clase == clase) for clase in TITULOS}
        self.stdout.write(
            self.style.SUCCESS(
                f"Listo: {resumen[CLARO]} claros, {resumen[AMBIGUO]} ambiguos, "
                f"{resumen[HOMONIMOS]} homónimos, {len(con_sobrante)} nombres por limpiar."
            )
        )
