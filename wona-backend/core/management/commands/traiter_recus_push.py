from django.core.management.base import BaseCommand

from core.push import traiter_recus_push


class Command(BaseCommand):
    help = "Lit les accusés de réception Expo Push et désactive les jetons morts."

    def handle(self, *args, **options):
        statistiques = traiter_recus_push()
        self.stdout.write(
            self.style.SUCCESS(
                f"{statistiques['traites']} accusé(s) traité(s), "
                f"{statistiques['jetons_desactives']} jeton(s) désactivé(s)."
            )
        )
