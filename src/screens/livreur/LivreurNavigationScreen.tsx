import React, { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Linking, StyleSheet, Text, View } from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import type { RootStackParamList } from '../../navigation/types';
import type { Delivery } from '../../types/api';
import { deliveryApi } from '../../services/api';
import {
  resolveAddressCoordinate,
  storedCoordinate,
  type RouteCoordinate,
} from '../../services/locationResolver';
import { colors, radii, shadow, spacing } from '../../theme';
import Button from '../../components/Button';
import LocationPickerModal from '../../components/LocationPickerModal';
import TopBar from '../../components/TopBar';
import WonaMap from '../../components/WonaMap';

type Props = NativeStackScreenProps<RootStackParamList, 'LivreurNavigation'>;

type Destination = {
  coordinate: RouteCoordinate | null;
  address: string;
  label: string;
  requiresConfirmation: boolean;
};

async function resolveDestination(delivery: Delivery): Promise<Destination> {
  const towardPickup = ['acceptee', 'en_route_retrait', 'arrive_retrait'].includes(delivery.statut);
  const stored = towardPickup
    ? storedCoordinate(delivery.depart_latitude, delivery.depart_longitude)
    : storedCoordinate(delivery.arrivee_latitude, delivery.arrivee_longitude);
  const address = towardPickup ? delivery.adresse_depart : delivery.adresse_arrivee;
  const coordinate = stored || (await resolveAddressCoordinate(address));
  return {
    coordinate,
    address,
    label: towardPickup ? 'Point de retrait' : 'Point de livraison',
    requiresConfirmation: !stored,
  };
}

function googleMapsUrl(destination: Destination) {
  const target = destination.coordinate
    ? `${destination.coordinate.latitude},${destination.coordinate.longitude}`
    : destination.address;
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(target)}&travelmode=driving`;
}

function wazeUrl(destination: Destination) {
  if (!destination.coordinate) return null;
  const { latitude, longitude } = destination.coordinate;
  return `https://waze.com/ul?ll=${latitude}%2C${longitude}&navigate=yes`;
}

export default function LivreurNavigationScreen({ navigation, route }: Props) {
  const [delivery, setDelivery] = useState<Delivery | null>(null);
  const [destination, setDestination] = useState<Destination | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retryKey, setRetryKey] = useState(0);
  const [pickerVisible, setPickerVisible] = useState(false);
  const [pickerInitial, setPickerInitial] = useState<RouteCoordinate | null>(null);

  useEffect(() => {
    let cancelled = false;

    const loadDestination = async () => {
      setLoading(true);
      setError('');
      try {
        const course = await deliveryApi.get(route.params.courseId);
        if (cancelled) return;
        setDelivery(course);
        const resolved = await resolveDestination(course);
        if (cancelled) return;
        setDestination({
          ...resolved,
          coordinate: resolved.requiresConfirmation ? null : resolved.coordinate,
        });
        setPickerInitial(resolved.coordinate);
        if (resolved.requiresConfirmation) setPickerVisible(true);
      } catch (loadError) {
        if (cancelled) return;
        setError(
          loadError instanceof Error
            ? loadError.message
            : 'Impossible de préparer la navigation.',
        );
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    loadDestination().catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [retryKey, route.params.courseId]);

  const points = useMemo(() => {
    if (!destination?.coordinate) return [];
    return [
      {
        ...destination.coordinate,
        title: destination.label,
        description: destination.address,
      },
    ];
  }, [destination]);

  const confirmDestination = (coordinate: RouteCoordinate) => {
    setDestination((current) =>
      current
        ? { ...current, coordinate, requiresConfirmation: false }
        : { coordinate, address: '', label: 'Destination', requiresConfirmation: false },
    );
    setPickerInitial(coordinate);
    setPickerVisible(false);
  };

  const openExternal = async (url: string) => {
    try {
      await Linking.openURL(url);
      setError('');
    } catch {
      setError('Aucune application de navigation compatible n’est installée sur ce téléphone.');
    }
  };

  const waze = destination ? wazeUrl(destination) : null;

  return (
    <View style={styles.container}>
      <TopBar
        title={delivery?.reference ? `Navigation · ${delivery.reference}` : 'Navigation Wona'}
        onBack={() => navigation.goBack()}
      />

      {loading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
          <Text style={styles.loadingText}>Préparation de la destination…</Text>
        </View>
      ) : !destination ? (
        <View style={styles.center}>
          <MaterialCommunityIcons
            name="map-marker-alert-outline"
            size={32}
            color={colors.error}
          />
          <Text style={styles.errorText}>{error || 'Destination indisponible.'}</Text>
          <Button
            label="Réessayer"
            icon="refresh"
            variant="secondary"
            onPress={() => setRetryKey((value) => value + 1)}
          />
          <Button
            label="Retour à la course"
            icon="arrow-left"
            iconPosition="left"
            variant="ghost"
            onPress={() => navigation.goBack()}
          />
        </View>
      ) : (
        <>
          <View style={styles.mapContainer}>
            <WonaMap style={StyleSheet.absoluteFill} points={points} showRoute={false} />
          </View>

          <View style={styles.panel}>
            <View style={styles.destinationCard}>
              <View style={styles.destinationIcon}>
                <MaterialCommunityIcons
                  name="map-marker"
                  size={24}
                  color={colors.white}
                />
              </View>
              <View style={styles.destinationText}>
                <Text style={styles.destinationLabel}>{destination.label}</Text>
                <Text style={styles.destinationAddress}>
                  {destination.address || 'Position confirmée sur la carte'}
                </Text>
                {destination.coordinate ? (
                  <Text style={styles.coordinates}>
                    {destination.coordinate.latitude.toFixed(5)},{' '}
                    {destination.coordinate.longitude.toFixed(5)}
                  </Text>
                ) : (
                  <Text style={styles.coordinates}>Position à confirmer sur la carte</Text>
                )}
              </View>
            </View>

            {error ? <Text style={styles.errorText}>{error}</Text> : null}

            <Button
              label="Ouvrir dans Google Maps"
              icon="google-maps"
              onPress={() => openExternal(googleMapsUrl(destination))}
            />
            {waze ? (
              <Button
                label="Ouvrir dans Waze"
                icon="car"
                variant="secondary"
                onPress={() => openExternal(waze)}
              />
            ) : null}
            <Button
              label="Confirmer ou modifier le point"
              icon="map-marker"
              variant="secondary"
              onPress={() => {
                setPickerInitial(destination.coordinate);
                setPickerVisible(true);
              }}
            />

            <Text style={styles.hint}>
              Le guidage GPS est assuré par l’application choisie. Revenez sur Wona pour
              confirmer la remise avec le code PIN du destinataire.
            </Text>

            <Button
              label="Retour à la course"
              icon="arrow-left"
              iconPosition="left"
              variant="ghost"
              onPress={() => navigation.goBack()}
            />
          </View>

          <LocationPickerModal
            visible={pickerVisible}
            title={`Confirmer le ${destination.label.toLowerCase()}`}
            description="Le lien reçu n’avait pas de position enregistrée. Vérifiez l’épingle avant d’ouvrir la navigation."
            initialCoordinate={pickerInitial}
            onClose={() => {
              if (destination.coordinate || !destination.requiresConfirmation) {
                setPickerVisible(false);
              } else {
                navigation.goBack();
              }
            }}
            onConfirm={confirmDestination}
          />
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.md,
    padding: spacing.container,
  },
  loadingText: { color: colors.textPrimary, fontSize: 13, fontWeight: '600' },
  errorText: {
    textAlign: 'center',
    fontSize: 13,
    lineHeight: 18,
    color: colors.error,
  },
  mapContainer: { flex: 1, minHeight: 240, backgroundColor: colors.surfaceHigh },
  panel: {
    padding: spacing.md,
    gap: spacing.sm,
    borderTopLeftRadius: radii.xl,
    borderTopRightRadius: radii.xl,
    backgroundColor: colors.background,
  },
  destinationCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    padding: spacing.sm,
    borderRadius: radii.lg,
    backgroundColor: colors.surfaceLow,
  },
  destinationIcon: {
    width: 46,
    height: 46,
    borderRadius: radii.md,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.primary,
  },
  destinationText: { flex: 1 },
  destinationLabel: { fontSize: 11, color: colors.textSecondary },
  destinationAddress: {
    marginTop: 2,
    fontSize: 14,
    fontWeight: '700',
    color: colors.textPrimary,
  },
  coordinates: { marginTop: 2, fontSize: 11, color: colors.textSecondary },
  hint: {
    fontSize: 12,
    lineHeight: 17,
    color: colors.textSecondary,
    textAlign: 'center',
  },
});
