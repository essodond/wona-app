"""Recopie les fichiers média locaux vers le stockage objet configuré."""

from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.files.storage import FileSystemStorage, default_storage
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = (
        "Téléverse les fichiers de MEDIA_ROOT vers le stockage par défaut "
        "(Cloudflare R2 / S3). Les fichiers déjà présents sont ignorés."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default=str(settings.MEDIA_ROOT),
            help="Dossier source (MEDIA_ROOT par défaut).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Affiche ce qui serait copié sans rien envoyer.",
        )

    def handle(self, *args, **options):
        if isinstance(default_storage, FileSystemStorage):
            raise CommandError(
                "Le stockage par défaut est encore le disque local. "
                "Configurez STORAGE_S3_BUCKET et ses identifiants."
            )
        source = Path(options["source"]).resolve()
        if not source.is_dir():
            raise CommandError(f"Dossier source introuvable : {source}")

        copies = 0
        ignores = 0
        for chemin in sorted(source.rglob("*")):
            if not chemin.is_file():
                continue
            nom = chemin.relative_to(source).as_posix()
            if default_storage.exists(nom):
                ignores += 1
                continue
            if options["dry_run"]:
                self.stdout.write(f"[dry-run] {nom}")
            else:
                with chemin.open("rb") as flux:
                    default_storage.save(nom, File(flux, name=nom))
            copies += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{copies} fichier(s) copié(s), {ignores} déjà présent(s)."
            )
        )
