from django.core.management.base import BaseCommand

from courses.services import (
    expirer_courses_en_attente,
    liberer_courses_sans_arrivee,
)


class Command(BaseCommand):
    help = (
        "Applique les délais de service : expiration des demandes sans "
        "livreur et remise en attente des courses dont le livreur n'est pas "
        "arrivé au retrait."
    )

    def handle(self, *args, **options):
        expirees = expirer_courses_en_attente()
        liberees = liberer_courses_sans_arrivee()
        self.stdout.write(
            self.style.SUCCESS(
                f"{expirees} demande(s) expirée(s), "
                f"{liberees} course(s) remise(s) aux livreurs disponibles."
            )
        )
