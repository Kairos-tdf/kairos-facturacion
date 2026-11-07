from pathlib import Path
from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea roles y, opcionalmente, el primer administrador local. No reemplaza contraseñas existentes."

    def add_arguments(self, parser):
        parser.add_argument("--admin-user")
        parser.add_argument("--password-file", type=Path)

    def handle(self, *args, **options):
        for name, codes in {
            "Consulta": ["view_invoice"],
            "Operación": ["view_invoice", "operate_billing"],
            "Administración": ["view_invoice", "operate_billing", "review_billing"],
        }.items():
            group, _ = Group.objects.get_or_create(name=name)
            group.permissions.set(Permission.objects.filter(content_type__app_label="billing", codename__in=codes))
        self.stdout.write("Roles creados/actualizados.")
        if options["admin_user"]:
            if User.objects.filter(username=options["admin_user"]).exists():
                self.stdout.write("El usuario ya existe; no se cambió su contraseña.")
                return
            path = options["password_file"]
            if not path or not path.is_file():
                raise CommandError("Falta archivo de contraseña para el administrador.")
            password = path.read_text().strip()
            if len(password) < 16:
                raise CommandError("Se requiere una contraseña de al menos 16 caracteres.")
            User.objects.create_superuser(options["admin_user"], "", password)
            self.stdout.write("Administrador creado. La contraseña no se muestra en logs.")
