import React, { useCallback, useState } from 'react';
import {
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import * as Location from 'expo-location';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { RootStackParamList } from '../../navigation/types';
import type { DriverProfile } from '../../types/api';
import { driverApi } from '../../services/api';
import { useDeliveries } from '../../context/DeliveryContext';
import { money } from '../../utils/format';
import { LinearGradient } from 'expo-linear-gradient';
import { colors, fonts, gradients, radii, shadow, spacing, TAB_BAR_SPACE } from '../../theme';
import GlassSurface from '../../components/GlassSurface';

export default function LivreurAccueilScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const insets = useSafeAreaInsets();
  const { available, refreshAvailable, refreshStats, stats, loading } = useDeliveries();
  const [profile, setProfile] = useState<DriverProfile | null>(null);
  const [changing, setChanging] = useState(false);

  const load = useCallback(async () => {
    const value = await driverApi.profile();
    setProfile(value);
    await Promise.all([
      value.statut_disponibilite === 'disponible' ? refreshAvailable() : Promise.resolve([]),
      refreshStats(),
    ]);
  }, [refreshAvailable, refreshStats]);

  useFocusEffect(
    useCallback(() => {
      load().catch(() => {});
    }, [load]),
  );

  const setAvailability = async (enabled: boolean) => {
    if (changing) return;
    setChanging(true);
    try {
      if (enabled) {
        const permission = await Location.requestForegroundPermissionsAsync();
        if (permission.status !== 'granted') {
          Alert.alert(
            'Position nécessaire',
            'La position est requise pour recevoir les demandes proches.',
          );
          return;
        }
        const current = await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.Balanced,
        });
        const point = {
          latitude: Number(current.coords.latitude.toFixed(6)),
          longitude: Number(current.coords.longitude.toFixed(6)),
        };
        await driverApi.updatePosition(point.latitude, point.longitude);
      }
      const value = await driverApi.setAvailability(enabled);
      setProfile(value);
      if (enabled) await refreshAvailable();
    } catch (error) {
      Alert.alert('Disponibilité non modifiée', error instanceof Error ? error.message : 'Réessayez.');
    } finally {
      setChanging(false);
    }
  };

  const online = profile?.statut_disponibilite === 'disponible';
  const active = profile?.statut_disponibilite === 'en_livraison';
  const enabled = online || active;
  const statusLabel = active ? 'En livraison' : online ? 'Disponible' : 'Hors ligne';

  return (
    <View style={styles.container}>
      <View pointerEvents="none" style={styles.halo} />
      <ScrollView
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.primary} />}
        contentContainerStyle={[styles.content, { paddingTop: insets.top + spacing.sm }]}
      >
        <View style={styles.header}>
          <View style={{ flex: 1 }}>
            <Text style={styles.sub}>Espace livreur</Text>
            <Text style={styles.title} numberOfLines={1}>
              Bonjour{profile?.nom ? `, ${profile.nom.split(' ')[0]}` : ''}
            </Text>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Notifications"
            onPress={() => navigation.navigate('Notifications')}
            style={({ pressed }) => pressed && { transform: [{ scale: 0.94 }] }}
          >
            <GlassSurface radius={24} interactive style={styles.bell}>
              <MaterialCommunityIcons name="bell-outline" size={23} color={colors.ink} />
            </GlassSurface>
          </Pressable>
        </View>

        <LinearGradient colors={gradients.night} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.statusCard}>
          <View pointerEvents="none" style={styles.statusGlow} />
          <View style={styles.statusRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.statusCaption}>Statut</Text>
              <View style={styles.statusLine}>
                <View
                  style={[
                    styles.statusDot,
                    { backgroundColor: active ? colors.primaryLight : online ? colors.successBright : colors.textTertiary },
                  ]}
                />
                <Text style={styles.statusText}>{statusLabel}</Text>
              </View>
            </View>
            <Pressable
              accessibilityRole="switch"
              accessibilityLabel="Disponibilité"
              accessibilityState={{ checked: enabled, disabled: changing || active }}
              disabled={changing || active}
              onPress={() => setAvailability(!enabled)}
              style={[styles.switchTrack, !enabled && styles.switchTrackOff, (changing || active) && { opacity: 0.6 }]}
            >
              {enabled ? (
                <LinearGradient colors={gradients.primary} style={[StyleSheet.absoluteFill, { borderRadius: 19 }]} />
              ) : null}
              <View style={[styles.switchThumb, enabled && { alignSelf: 'flex-end' }]} />
            </Pressable>
          </View>
          <View style={styles.statsRow}>
            <View style={{ flex: 1.4 }}>
              <Text style={styles.statCaption}>Gains livrés</Text>
              <Text style={styles.statValue} numberOfLines={1}>
                {money(stats?.montant_livraisons)}
              </Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.statCaption}>Courses</Text>
              <Text style={styles.statValue}>{stats?.livrees || 0}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.statCaption}>Note</Text>
              <Text style={styles.statValue}>
                {profile?.note_moyenne ? Number(profile.note_moyenne).toFixed(1).replace('.', ',') : '—'}
              </Text>
            </View>
          </View>
        </LinearGradient>

        <View style={styles.sectionHeader}>
          <Text style={styles.sectionTitle}>Demandes proches</Text>
          {online && available.length ? (
            <Text style={styles.sectionCount}>
              {available.length} disponible{available.length > 1 ? 's' : ''}
            </Text>
          ) : null}
        </View>

        {!online ? (
          <View style={styles.empty}>
            <MaterialCommunityIcons name={active ? 'moped' : 'power'} size={34} color={colors.primaryDeep} />
            <Text style={styles.emptyTitle}>{active ? 'Course en cours' : 'Passez disponible'}</Text>
            <Text style={styles.emptyText}>
              {active
                ? 'Terminez votre livraison pour recevoir de nouvelles demandes.'
                : 'Les demandes proches s’afficheront ici.'}
            </Text>
          </View>
        ) : !available.length ? (
          <View style={styles.empty}>
            <MaterialCommunityIcons name="radar" size={34} color={colors.primaryDeep} />
            <Text style={styles.emptyTitle}>Aucune demande pour le moment</Text>
            <Text style={styles.emptyText}>Tirez vers le bas pour actualiser.</Text>
          </View>
        ) : (
          available.map((request) => (
            <Pressable
              key={request.id}
              accessibilityRole="button"
              onPress={() => navigation.navigate('LivreurDetailDemande', { courseId: request.id })}
              style={({ pressed }) => [styles.request, shadow.soft, pressed && { transform: [{ scale: 0.98 }] }]}
            >
              <View style={styles.requestTop}>
                <View style={styles.distanceChip}>
                  <Text style={styles.distanceText}>
                    {request.distance_estimee_km ? `${request.distance_estimee_km} km` : 'Distance à confirmer'}
                  </Text>
                </View>
                {request.urgence !== 'normale' ? <Text style={styles.urgent}>{request.urgence_label}</Text> : null}
                <Text style={styles.requestPrice}>{money(request.prix_livraison)}</Text>
              </View>
              <View style={styles.route}>
                <View style={styles.routeRail}>
                  <View style={styles.routeStart} />
                  <View style={styles.routeLine} />
                  <View style={styles.routeEnd} />
                </View>
                <View style={{ flex: 1, gap: 12 }}>
                  <Text style={styles.routeText} numberOfLines={1}>
                    {request.zone_depart}
                  </Text>
                  <Text style={styles.routeText} numberOfLines={1}>
                    {request.zone_arrivee}
                  </Text>
                </View>
              </View>
              <View style={styles.requestFooter}>
                <Text style={styles.metaText} numberOfLines={1}>
                  {request.taille_label} · {request.vendeur.nom}
                </Text>
                <View style={styles.viewButton}>
                  <Text style={styles.viewButtonText}>Voir</Text>
                  <MaterialCommunityIcons name="chevron-right" size={18} color={colors.white} />
                </View>
              </View>
            </Pressable>
          ))
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.canvas },
  halo: {
    position: 'absolute',
    top: -140,
    right: -100,
    width: 340,
    height: 340,
    borderRadius: 170,
    backgroundColor: 'rgba(255,182,136,0.35)',
  },
  content: { paddingHorizontal: spacing.container, paddingBottom: TAB_BAR_SPACE, gap: 14 },
  header: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, marginBottom: 4 },
  sub: { fontFamily: fonts.semibold, fontSize: 13, color: colors.textSecondary },
  title: { fontFamily: fonts.extrabold, fontSize: 28, letterSpacing: -0.8, color: colors.ink },
  bell: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  statusCard: { borderRadius: 28, padding: 20, gap: 18, overflow: 'hidden' },
  statusGlow: {
    position: 'absolute',
    right: -50,
    bottom: -90,
    width: 220,
    height: 220,
    borderRadius: 110,
    backgroundColor: 'rgba(232,121,30,0.35)',
  },
  statusRow: { flexDirection: 'row', alignItems: 'center' },
  statusCaption: { fontFamily: fonts.regular, fontSize: 13, color: '#D9CCC2' },
  statusLine: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 2 },
  statusDot: { width: 10, height: 10, borderRadius: 5 },
  statusText: { fontFamily: fonts.extrabold, fontSize: 20, color: colors.white },
  switchTrack: { width: 64, height: 38, borderRadius: 19, padding: 3, justifyContent: 'center' },
  switchTrackOff: { backgroundColor: 'rgba(255,255,255,0.18)' },
  switchThumb: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.white, ...shadow.soft },
  statsRow: { flexDirection: 'row', gap: 10 },
  statCaption: { fontFamily: fonts.regular, fontSize: 12, color: '#D9CCC2' },
  statValue: { fontFamily: fonts.extrabold, fontSize: 17, color: colors.white, marginTop: 2 },
  sectionHeader: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', marginTop: 8 },
  sectionTitle: { fontFamily: fonts.extrabold, fontSize: 20, letterSpacing: -0.4, color: colors.ink },
  sectionCount: { fontFamily: fonts.semibold, fontSize: 13, color: colors.textSecondary },
  request: {
    backgroundColor: colors.white,
    borderRadius: radii.lg + 4,
    borderWidth: 1,
    borderColor: '#F3E8DF',
    padding: spacing.md,
    gap: 14,
  },
  requestTop: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  distanceChip: { backgroundColor: colors.primarySoft, borderRadius: 10, paddingHorizontal: 10, paddingVertical: 5 },
  distanceText: { fontFamily: fonts.bold, fontSize: 12, color: colors.primaryText },
  urgent: { fontFamily: fonts.bold, fontSize: 12, color: colors.error },
  requestPrice: { marginLeft: 'auto', fontFamily: fonts.extrabold, fontSize: 18, letterSpacing: -0.3, color: colors.ink },
  route: { flexDirection: 'row', gap: 12 },
  routeRail: { alignItems: 'center', paddingTop: 5 },
  routeStart: { width: 10, height: 10, borderRadius: 5, borderWidth: 3, borderColor: colors.primary },
  routeLine: { width: 2, height: 20, backgroundColor: '#EFE6DE' },
  routeEnd: { width: 10, height: 10, borderRadius: 2, backgroundColor: colors.ink },
  routeText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  requestFooter: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  metaText: { flex: 1, fontFamily: fonts.regular, fontSize: 13, color: colors.textSecondary },
  viewButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 2,
    backgroundColor: colors.ink,
    borderRadius: 18,
    paddingLeft: 14,
    paddingRight: 8,
    height: 36,
  },
  viewButtonText: { fontFamily: fonts.bold, fontSize: 14, color: colors.white },
  empty: {
    alignItems: 'center',
    backgroundColor: colors.white,
    borderRadius: radii.lg + 4,
    paddingVertical: 28,
    paddingHorizontal: spacing.lg,
    gap: 4,
  },
  emptyTitle: { fontFamily: fonts.bold, fontSize: 16, color: colors.ink, marginTop: 6 },
  emptyText: { fontFamily: fonts.regular, fontSize: 14, color: colors.textSecondary, textAlign: 'center' },
});
