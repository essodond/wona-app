"""Règles communes aux fichiers téléversés (taille, format réel, nom)."""

import uuid
from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible


SIGNATURES = {
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "pdf": (b"%PDF-",),
}


EXTENSIONS_STOCKEES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".pdf"}


@deconstructible
class CheminAleatoire:
    """Remplace le nom d'origine par un identifiant imprévisible.

    Le nom fourni par le client n'est jamais conservé : il pourrait contenir
    des données personnelles et rendrait l'URL du fichier devinable.
    """

    def __init__(self, dossier):
        self.dossier = dossier.rstrip("/") + "/"

    def __call__(self, instance, nom_origine):
        # Seules des extensions inoffensives sont conservées : un fichier ne
        # peut jamais être stocké en .html ou .svg, même si son contenu passe
        # la validation d'image.
        extension = Path(nom_origine).suffix.lower()
        if extension not in EXTENSIONS_STOCKEES:
            extension = ""
        return f"{self.dossier}{uuid.uuid4().hex}{extension}"

    def __eq__(self, other):
        return isinstance(other, CheminAleatoire) and other.dossier == self.dossier


@deconstructible
class ValidateurFichier:
    """Vérifie la taille, l'extension et la signature binaire du fichier."""

    def __init__(self, extensions=("jpg", "jpeg", "png"), taille_max_mo=5):
        self.extensions = tuple(extensions)
        self.taille_max_mo = taille_max_mo

    def __call__(self, fichier):
        # Un fichier déjà stocké a été validé à son arrivée : le relire (admin,
        # full_clean) le téléchargerait et échouerait s'il a disparu du disque.
        if fichier is None or getattr(fichier, "_committed", False):
            return
        if fichier.size > self.taille_max_mo * 1024 * 1024:
            raise ValidationError(
                f"Le fichier ne doit pas dépasser {self.taille_max_mo} Mo."
            )
        extension = Path(fichier.name or "").suffix.lower().lstrip(".")
        if extension not in self.extensions:
            raise ValidationError(
                "Format non autorisé. Formats acceptés : "
                + ", ".join(e.upper() for e in self.extensions)
                + "."
            )
        position = fichier.tell() if hasattr(fichier, "tell") else 0
        fichier.seek(0)
        entete = fichier.read(8)
        fichier.seek(position)
        if not any(entete.startswith(sig) for sig in SIGNATURES[extension]):
            raise ValidationError("Le contenu du fichier ne correspond pas à son format.")

    def __eq__(self, other):
        return (
            isinstance(other, ValidateurFichier)
            and other.extensions == self.extensions
            and other.taille_max_mo == self.taille_max_mo
        )


@deconstructible
class ValidateurTaille:
    """Limite de taille seule, pour les ImageField : Pillow vérifie déjà que
    le contenu est une image réelle, quel que soit le nom donné par le
    téléphone."""

    def __init__(self, taille_max_mo=6):
        self.taille_max_mo = taille_max_mo

    def __call__(self, fichier):
        if fichier is None or getattr(fichier, "_committed", False):
            return
        if fichier.size > self.taille_max_mo * 1024 * 1024:
            raise ValidationError(
                f"Le fichier ne doit pas dépasser {self.taille_max_mo} Mo."
            )

    def __eq__(self, other):
        return (
            isinstance(other, ValidateurTaille)
            and other.taille_max_mo == self.taille_max_mo
        )


valider_taille_image = ValidateurTaille(6)
valider_document = ValidateurFichier(("jpg", "jpeg", "png", "pdf"), 5)


def url_signe(fichier):
    """URL temporaire d'un fichier privé (10 min avec le stockage objet).

    Avec Cloudflare R2 / S3, ``fichier.url`` produit une URL signée valable
    ``STORAGE_URL_EXPIRE_SECONDS``. En local, l'URL de développement est
    renvoyée telle quelle. Un fichier absent ne fait jamais échouer l'API.
    """

    if not fichier:
        return None
    try:
        return fichier.url
    except (ValueError, OSError):
        return None

