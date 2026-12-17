import math
from decimal import Decimal

from rest_framework import serializers

from accounts.validators import normaliser_telephone
from core.fichiers import url_signe, valider_taille_image
from core.models import ParametresPlateforme

from .models import (
    Avis,
    Course,
    HistoriqueStatut,
    MessageCourse,
    Paiement,
    Signalement,
)


def estimer_distance_km(lat1, lng1, lat2, lng2):
    """Distance routière estimée : vol d'oiseau majoré de 30 %."""

    rayon_terre_km = 6371
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    vol_oiseau = 2 * rayon_terre_km * math.asin(math.sqrt(a))
    return Decimal(str(round(vol_oiseau * 1.3, 2)))


STATUTS_ACTIFS = {
    "acceptee",
    "en_route_retrait",
    "arrive_retrait",
    "colis_recupere",
    "en_livraison",
    "echec",
}


class HistoriqueStatutSerializer(serializers.ModelSerializer):
    auteur = serializers.CharField(source="utilisateur.nom_complet", read_only=True)
    libelle = serializers.SerializerMethodField()

    class Meta:
        model = HistoriqueStatut
        fields = [
            "id",
            "ancien_statut",
            "nouveau_statut",
            "libelle",
            "auteur",
            "commentaire",
            "date_creation",
        ]

    def get_libelle(self, obj):
        return dict(Course.STATUT_CHOICES).get(obj.nouveau_statut, obj.nouveau_statut)


class PaiementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paiement
        fields = [
            "id",
            "type",
            "montant",
            "methode",
            "reference",
            "statut",
            "date_creation",
            "paye_le",
        ]
        read_only_fields = fields


class AvisSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.CharField(source="auteur.nom_complet", read_only=True)

    class Meta:
        model = Avis
        fields = ["id", "auteur_nom", "note", "commentaire", "date_creation"]
        read_only_fields = ["id", "auteur_nom", "date_creation"]


class SignalementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Signalement
        fields = [
            "id",
            "motif",
            "description",
            "preuve",
            "statut",
            "resolution",
            "date_creation",
            "resolu_le",
        ]
        read_only_fields = [
            "id",
            "statut",
            "resolution",
            "date_creation",
            "resolu_le",
        ]


class MessageCourseSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.CharField(source="auteur.nom_complet", read_only=True)
    auteur_role = serializers.CharField(source="auteur.role", read_only=True)

    class Meta:
        model = MessageCourse
        fields = [
            "id",
            "auteur_nom",
            "auteur_role",
            "contenu",
            "date_creation",
        ]
        read_only_fields = [
            "id",
            "auteur_nom",
            "auteur_role",
            "date_creation",
        ]


class CourseDisponibleSerializer(serializers.ModelSerializer):
    taille_label = serializers.CharField(
        source="get_taille_colis_display", read_only=True
    )
    urgence_label = serializers.CharField(source="get_urgence_display", read_only=True)
    vendeur = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "reference",
            "zone_depart",
            "zone_arrivee",
            "distance_estimee_km",
            "description_colis",
            "taille_colis",
            "taille_label",
            "prix_livraison",
            "urgence",
            "urgence_label",
            "date_creation",
            "vendeur",
        ]

    def get_vendeur(self, obj):
        return {
            "nom": obj.vendeur.nom,
            "note_moyenne": obj.vendeur.note_moyenne,
            "nombre_avis": obj.vendeur.nombre_avis,
        }


class CourseSerializer(serializers.ModelSerializer):
    vendeur_detail = serializers.SerializerMethodField()
    livreur_detail = serializers.SerializerMethodField()
    statut_label = serializers.CharField(source="get_statut_display", read_only=True)
    historique_statuts = HistoriqueStatutSerializer(many=True, read_only=True)
    paiements = PaiementSerializer(many=True, read_only=True)
    avis = AvisSerializer(many=True, read_only=True)
    peut_modifier = serializers.SerializerMethodField()
    peut_annuler = serializers.SerializerMethodField()
    informations_masquees = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "reference",
            "vendeur",
            "vendeur_detail",
            "livreur",
            "livreur_detail",
            "destinataire_nom",
            "destinataire_telephone",
            "adresse_depart",
            "zone_depart",
            "depart_latitude",
            "depart_longitude",
            "adresse_arrivee",
            "zone_arrivee",
            "arrivee_latitude",
            "arrivee_longitude",
            "distance_estimee_km",
            "description_colis",
            "taille_colis",
            "instructions",
            "photo_colis",
            "prix_livraison",
            "commission_wona",
            "montant_a_recuperer",
            "methode_paiement",
            "urgence",
            "statut",
            "statut_label",
            "paiement_confirme_le",
            "code_pin_apercu",
            "remise_confirmee_par_vendeur",
            "remise_confirmee_le",
            "preuve_livraison",
            "motif_annulation",
            "motif_echec",
            "date_creation",
            "date_modification",
            "publiee_le",
            "acceptee_le",
            "recuperee_le",
            "livree_le",
            "historique_statuts",
            "paiements",
            "avis",
            "peut_modifier",
            "peut_annuler",
            "informations_masquees",
        ]
        read_only_fields = [
            "id",
            "reference",
            "vendeur",
            "livreur",
            "distance_estimee_km",
            "commission_wona",
            "paiement_confirme_le",
            "statut",
            "code_pin_apercu",
            "remise_confirmee_par_vendeur",
            "remise_confirmee_le",
            "preuve_livraison",
            "motif_annulation",
            "motif_echec",
            "date_creation",
            "date_modification",
            "publiee_le",
            "acceptee_le",
            "recuperee_le",
            "livree_le",
            "historique_statuts",
            "paiements",
            "avis",
        ]

    def validate_destinataire_telephone(self, value):
        return normaliser_telephone(value)

    def validate_prix_livraison(self, value):
        params = ParametresPlateforme.charger()
        if not (params.prix_livraison_minimum <= value <= params.prix_livraison_maximum):
            raise serializers.ValidationError(
                f"Le prix doit être compris entre {params.prix_livraison_minimum} "
                f"et {params.prix_livraison_maximum} FCFA."
            )
        return value

    def validate_methode_paiement(self, value):
        # L'opérateur réel est choisi au moment du paiement. Les anciennes
        # versions de l'application envoient encore « especes » ou « tmoney » :
        # elles sont ramenées au Mobile Money, seul moyen accepté (D-01).
        return value if value in Course.METHODES_ACTIVES else "mixx"

    def get_livreur_detail(self, obj):
        """Fiche du livreur sans ses pièces d'identité.

        La position n'est communiquée que pendant la course : une fois la
        livraison terminée, le vendeur ne peut plus suivre le livreur.
        """

        livreur = obj.livreur
        if livreur is None:
            return None
        request = self.context.get("request")
        photo = url_signe(livreur.photo)
        if photo and request and photo.startswith("/"):
            photo = request.build_absolute_uri(photo)
        course_active = obj.statut in STATUTS_ACTIFS

        def decimal_ou_none(valeur):
            # Même format que les DecimalField DRF (chaîne) pour le mobile.
            return None if valeur is None else str(valeur)

        return {
            "id": str(livreur.id),
            "nom": livreur.nom,
            "telephone": livreur.utilisateur.telephone,
            "ville": livreur.ville,
            "moyen_transport": livreur.moyen_transport,
            "immatriculation_moto": livreur.immatriculation_moto,
            "photo": photo,
            "statut_verification": livreur.statut_verification,
            "statut_disponibilite": livreur.statut_disponibilite,
            "note_moyenne": decimal_ou_none(livreur.note_moyenne),
            "nombre_avis": livreur.nombre_avis,
            "derniere_position_lat": decimal_ou_none(
                livreur.derniere_position_lat if course_active else None
            ),
            "derniere_position_lng": decimal_ou_none(
                livreur.derniere_position_lng if course_active else None
            ),
            "position_mise_a_jour_le": (
                livreur.position_mise_a_jour_le if course_active else None
            ),
        }

    def get_vendeur_detail(self, obj):
        data = {
            "nom": obj.vendeur.nom,
            "note_moyenne": obj.vendeur.note_moyenne,
            "nombre_avis": obj.vendeur.nombre_avis,
        }
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return data
        user = request.user
        est_participant_accepte = (
            user.is_staff
            or obj.vendeur.utilisateur_id == user.id
            or (
                obj.livreur_id
                and obj.livreur.utilisateur_id == user.id
            )
        )
        if est_participant_accepte:
            data.update(
                {
                    "telephone": obj.vendeur.utilisateur.telephone,
                    "whatsapp": obj.vendeur.whatsapp
                    or obj.vendeur.utilisateur.whatsapp,
                }
            )
        return data

    def validate(self, attrs):
        # La distance n'est plus fournie par le client : elle est estimée ici
        # à partir des coordonnées, quand elles sont connues.
        coordonnees = [
            attrs.get("depart_latitude"),
            attrs.get("depart_longitude"),
            attrs.get("arrivee_latitude"),
            attrs.get("arrivee_longitude"),
        ]
        if all(valeur is not None for valeur in coordonnees):
            attrs["distance_estimee_km"] = estimer_distance_km(*coordonnees)
        if not attrs.get("zone_depart") and attrs.get("adresse_depart"):
            attrs["zone_depart"] = attrs["adresse_depart"][:120]
        if not attrs.get("zone_arrivee") and attrs.get("adresse_arrivee"):
            attrs["zone_arrivee"] = attrs["adresse_arrivee"][:120]
        return attrs

    def _est_masque(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return True
        user = request.user
        if user.is_staff:
            return False
        if user.role == "vendeur" and obj.vendeur.utilisateur_id == user.id:
            return False
        if (
            user.role == "livreur"
            and obj.livreur_id
            and obj.livreur.utilisateur_id == user.id
        ):
            return False
        return True

    def _peut_voir_apercu_pin(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        user = request.user
        return bool(
            user.is_staff
            or (
                user.role == "vendeur"
                and obj.vendeur.utilisateur_id == user.id
            )
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self._peut_voir_apercu_pin(instance):
            data["code_pin_apercu"] = ""
        data["photo_colis"] = url_signe(instance.photo_colis)
        data["preuve_livraison"] = url_signe(instance.preuve_livraison)
        if self._est_masque(instance):
            data["destinataire_nom"] = "Informations après acceptation"
            data["destinataire_telephone"] = None
            data["adresse_depart"] = instance.zone_depart
            data["adresse_arrivee"] = instance.zone_arrivee
            data["depart_latitude"] = None
            data["depart_longitude"] = None
            data["arrivee_latitude"] = None
            data["arrivee_longitude"] = None
            data["instructions"] = ""
            data["montant_a_recuperer"] = None
            data["photo_colis"] = None
            data["preuve_livraison"] = None
            # Les lignes de paiement (dont le montant à encaisser) et
            # l'historique restent réservés aux participants.
            data["paiements"] = []
            data["historique_statuts"] = []
        return data

    def get_peut_modifier(self, obj):
        request = self.context.get("request")
        return bool(
            request
            and request.user.is_authenticated
            and request.user.role == "vendeur"
            and obj.vendeur.utilisateur_id == request.user.id
            and obj.livreur_id is None
            and obj.statut in {"brouillon", "en_attente"}
        )

    def get_peut_annuler(self, obj):
        request = self.context.get("request")
        statuts_bloques = {
            "colis_recupere",
            "en_livraison",
            *Course.STATUTS_TERMINAUX,
        }
        return bool(
            request
            and request.user.is_authenticated
            and obj.statut not in statuts_bloques
            and (
                obj.vendeur.utilisateur_id == request.user.id
                or (
                    obj.livreur_id
                    and obj.livreur.utilisateur_id == request.user.id
                )
            )
        )

    def get_informations_masquees(self, obj):
        return self._est_masque(obj)


class TransitionStatutSerializer(serializers.Serializer):
    statut = serializers.ChoiceField(
        choices=[
            "en_route_retrait",
            "arrive_retrait",
            "colis_recupere",
            "en_livraison",
            "echec",
        ]
    )
    commentaire = serializers.CharField(
        max_length=500, required=False, allow_blank=True
    )


class ConfirmationPinSerializer(serializers.Serializer):
    # 6 chiffres ; les courses créées avant le passage à 6 gardent 4 chiffres.
    pin = serializers.RegexField(r"^(\d{4}|\d{6})$")
    # Photo obligatoire (décision D-04).
    preuve = serializers.ImageField(validators=[valider_taille_image])


class AnnulationSerializer(serializers.Serializer):
    motif = serializers.CharField(min_length=3, max_length=500)


class NoteSerializer(serializers.Serializer):
    note = serializers.IntegerField(min_value=1, max_value=5)
    commentaire = serializers.CharField(
        max_length=1000, required=False, allow_blank=True
    )
