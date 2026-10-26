import React, { useCallback } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import type { RootStackParamList } from '../../navigation/types';
import { useDeliveries } from '../../context/DeliveryContext';
import { useAuth } from '../../context/AuthContext';
import { STATUS_PROGRESS, TERMINAL_STATUSES } from '../../utils/format';
import { colors, fonts, gradients, radii, shadow, spacing, TAB_BAR_SPACE } from '../../theme';
import WonaMap from '../../components/WonaMap';
import GlassSurface from '../../components/GlassSurface';

const initials = (name?: string) =>
  (name || 'W')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('');

export default function VendeurAccueilScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const insets = useSafeAreaInsets();
  const { user } = useAuth();
  const { deliveries, refreshMine } = useDeliveries();

  useFocusEffect(
    useCallback(() => {
      refreshMine().catch(() => {});
    }, [refreshMine]),
  );

  const active = deliveries.find(
    (delivery) => !TERMINAL_STATUSES.includes(delivery.statut) && delivery.statut !== 'brouillon',
  );
  const inProgress = deliveries.filter(
    (delivery) => !TERMINAL_STATUSES.includes(delivery.statut) && delivery.statut !== 'brouillon',
  ).length;
  const delivered = deliveries.filter((delivery) => delivery.statut === 'livree').length;
  const driver = active?.livreur_detail;
  const progress = active ? STATUS_PROGRESS[active.statut] : 0;
  const points =
    driver?.derniere_position_lat && driver.derniere_position_lng
      ? [
          {
            latitude: Number(driver.derniere_position_lat),
            longitude: Number(driver.derniere_position_lng),
            title: driver.nom || 'Livreur',
          },
        ]
      : [];

  return (
    <View style={styles.container}>
      <WonaMap style={StyleSheet.absoluteFill} points={points} showRoute={false} />

      <View style={[styles.header, { top: insets.top + spacing.xs }]}>
        <GlassSurface radius={26} style={styles.greetingPill}>
          <LinearGradient colors={['#FFD2AC', colors.primary]} style={styles.avatar}>
            <Text style={styles.avatarText}>{initials(user?.nom_complet)}</Text>
          </LinearGradient>
          <View style={{ flex: 1 }}>
            <Text style={styles.hello}>Bonjour,</Text>
            <Text style={styles.name} numberOfLines={1}>
              {user?.nom_complet || 'Vendeur'}
            </Text>
          </View>
        </GlassSurface>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Notifications"
          onPress={() => navigation.navigate('Notifications')}
          style={({ pressed }) => pressed && { transform: [{ scale: 0.94 }] }}
        >
          <GlassSurface radius={26} interactive style={styles.bell}>
            <MaterialCommunityIcons name="bell-outline" size={23} color={colors.ink} />
          </GlassSurface>
        </Pressable>
      </View>

      <View style={[styles.sheet, { paddingBottom: TAB_BAR_SPACE }]}>
        <View style={styles.grabber} />
        <Text style={styles.sheetTitle}>{active ? 'En cours' : 'Prêt à expédier ?'}</Text>

        {active ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => navigation.navigate('VendeurSuivi', { courseId: active.id })}
            style={({ pressed }) => [styles.activeCard, pressed && { opacity: 0.9 }]}
          >
            <View style={styles.activeRow}>
              <View style={styles.packageIcon}>
                <MaterialCommunityIcons name="package-variant-closed" size={24} color={colors.primaryDeep} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.activeTitle} numberOfLines={1}>
                  {active.description_colis || active.reference} · {active.zone_arrivee || active.adresse_arrivee}
                </Text>
                <Text style={styles.activeSub} numberOfLines={1}>
                  {driver ? `${driver.nom}${driver.immatriculation_moto ? ` · ${driver.immatriculation_moto}` : ''}` : 'En attente d’un livreur'}
                </Text>
              </View>
              <MaterialCommunityIcons name="chevron-right" size={24} color={colors.textTertiary} />
            </View>
            <View style={styles.progressTrack}>
              <View style={[styles.progressFill, { width: `${Math.round(progress * 100)}%` }]} />
            </View>
            <Text style={styles.activeStatus}>{active.statut_label}</Text>
          </Pressable>
        ) : (
          <View style={styles.emptyCard}>
            <MaterialCommunityIcons name="package-variant" size={26} color={colors.primaryDeep} />
            <Text style={styles.emptyText}>
              Aucune livraison en cours. Publiez un colis, un livreur proche l’accepte en quelques minutes.
            </Text>
          </View>
        )}

        <Pressable
          accessibilityRole="button"
          onPress={() => navigation.navigate('VendeurPublierColis')}
          style={({ pressed }) => [styles.cta, shadow.button, pressed && { transform: [{ scale: 0.97 }] }]}
        >
          <LinearGradient colors={gradients.primary} style={[StyleSheet.absoluteFill, { borderRadius: radii.full }]} />
          <MaterialCommunityIcons name="plus" size={22} color={colors.white} />
          <Text style={styles.ctaText}>Publier un colis</Text>
        </Pressable>

        <View style={styles.stats}>
          <View style={styles.stat}>
            <Text style={styles.statValue}>{inProgress}</Text>
            <Text style={styles.statLabel}>En cours</Text>
          </View>
          <View style={styles.stat}>
            <Text style={styles.statValue}>{delivered}</Text>
            <Text style={styles.statLabel}>Livrées</Text>
          </View>
          <View style={styles.stat}>
            <Text style={styles.statValue}>{deliveries.length}</Text>
            <Text style={styles.statLabel}>Au total</Text>
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.canvas },
  header: {
    position: 'absolute',
    left: spacing.md,
    right: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  greetingPill: {
    flex: 1,
    height: 52,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingLeft: 6,
    paddingRight: 14,
  },
  avatar: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarText: { fontFamily: fonts.bold, fontSize: 15, color: '#4A1F00' },
  hello: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary },
  name: { fontFamily: fonts.bold, fontSize: 16, letterSpacing: -0.2, color: colors.ink },
  bell: { width: 52, height: 52, alignItems: 'center', justifyContent: 'center' },
  sheet: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: colors.white,
    borderTopLeftRadius: radii.sheet,
    borderTopRightRadius: radii.sheet,
    paddingHorizontal: spacing.container,
    paddingTop: 10,
    gap: 16,
    ...shadow.float,
  },
  grabber: { alignSelf: 'center', width: 38, height: 5, borderRadius: 3, backgroundColor: '#E7DDD5' },
  sheetTitle: { fontFamily: fonts.extrabold, fontSize: 24, letterSpacing: -0.6, color: colors.ink },
  activeCard: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: '#F6E3D3',
    borderRadius: 22,
    padding: spacing.md,
    gap: 12,
  },
  activeRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  packageIcon: {
    width: 46,
    height: 46,
    borderRadius: 15,
    backgroundColor: colors.white,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadow.soft,
  },
  activeTitle: { fontFamily: fonts.bold, fontSize: 16, color: colors.ink },
  activeSub: { fontFamily: fonts.regular, fontSize: 13, color: colors.textSecondary, marginTop: 2 },
  progressTrack: { height: 5, borderRadius: 3, backgroundColor: '#EFE6DE', overflow: 'hidden' },
  progressFill: { height: 5, borderRadius: 3, backgroundColor: colors.primary },
  activeStatus: { fontFamily: fonts.semibold, fontSize: 13, color: colors.primaryText },
  emptyCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: colors.surface,
    borderRadius: 22,
    padding: spacing.md,
  },
  emptyText: { flex: 1, fontFamily: fonts.regular, fontSize: 14, lineHeight: 20, color: colors.textSecondary },
  cta: {
    height: 58,
    borderRadius: radii.full,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  ctaText: { fontFamily: fonts.bold, fontSize: 17, letterSpacing: -0.2, color: colors.white },
  stats: { flexDirection: 'row', gap: 10 },
  stat: { flex: 1, backgroundColor: colors.surfaceLow, borderRadius: 18, padding: 12 },
  statValue: { fontFamily: fonts.extrabold, fontSize: 20, color: colors.ink },
  statLabel: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary, marginTop: 2 },
});
