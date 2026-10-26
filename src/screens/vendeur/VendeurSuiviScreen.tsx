import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Linking,
  Pressable,
  Share,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import type { RootStackParamList } from '../../navigation/types';
import type { Delivery } from '../../types/api';
import { deliveryApi } from '../../services/api';
import { deliveryPinStorage } from '../../services/storage';
import { STATUS_PROGRESS, TERMINAL_STATUSES, dateTime, money } from '../../utils/format';
import { colors, fonts, radii, shadow, spacing } from '../../theme';
import TopBar from '../../components/TopBar';
import Button from '../../components/Button';
import WonaMap from '../../components/WonaMap';
import KeyboardScroll from '../../components/KeyboardScroll';
import PaymentCard from '../../components/PaymentCard';

type Props = NativeStackScreenProps<RootStackParamList, 'VendeurSuivi'>;

export default function VendeurSuiviScreen({ navigation, route }: Props) {
  const [delivery, setDelivery] = useState<Delivery | null>(null);
  const [pin, setPin] = useState<string | null>(null);
  const [motif, setMotif] = useState('');
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    const value = await deliveryApi.get(route.params.courseId);
    setDelivery(value);
  }, [route.params.courseId]);
  const reload = useCallback(() => {
    load().catch(() => {});
  }, [load]);

  useEffect(() => {
    load().catch((error) =>
      Alert.alert('Suivi indisponible', error instanceof Error ? error.message : 'Réessayez.'),
    );
    deliveryPinStorage.get(route.params.courseId).then(setPin);
    const interval = setInterval(() => load().catch(() => {}), 10000);
    return () => clearInterval(interval);
  }, [load, route.params.courseId]);

  const points = useMemo(() => {
    if (!delivery) return [];
    const result = [];
    if (delivery.depart_latitude && delivery.depart_longitude) {
      result.push({
        latitude: Number(delivery.depart_latitude),
        longitude: Number(delivery.depart_longitude),
        title: 'Retrait',
        description: delivery.adresse_depart,
        color: colors.primary,
      });
    }
    if (delivery.arrivee_latitude && delivery.arrivee_longitude) {
      result.push({
        latitude: Number(delivery.arrivee_latitude),
        longitude: Number(delivery.arrivee_longitude),
        title: 'Destination',
        description: delivery.adresse_arrivee,
        color: colors.primaryDark,
      });
    }
    const driver = delivery.livreur_detail;
    if (driver?.derniere_position_lat && driver.derniere_position_lng) {
      result.push({
        latitude: Number(driver.derniere_position_lat),
        longitude: Number(driver.derniere_position_lng),
        title: driver.nom || 'Livreur',
        color: colors.tertiary,
      });
    }
    return result;
  }, [delivery]);

  const execute = async (action: () => Promise<Delivery>, success?: string) => {
    setLoading(true);
    try {
      const value = await action();
      setDelivery(value);
      if (success) Alert.alert('Terminé', success);
    } catch (error) {
      Alert.alert('Action impossible', error instanceof Error ? error.message : 'Réessayez.');
    } finally {
      setLoading(false);
    }
  };

  const regeneratePin = async () => {
    setLoading(true);
    try {
      const response = await deliveryApi.regeneratePin(route.params.courseId);
      await deliveryPinStorage.set(route.params.courseId, response.code_pin_livraison);
      setPin(response.code_pin_livraison);
      Alert.alert('Nouveau PIN', `Le nouveau code de remise est ${response.code_pin_livraison}.`);
    } catch (error) {
      Alert.alert('PIN non régénéré', error instanceof Error ? error.message : 'Réessayez.');
    } finally {
      setLoading(false);
    }
  };

  const sharePin = async () => {
    if (!pin || !delivery) {
      Alert.alert(
        'PIN indisponible',
        'Ce PIN n’est plus enregistré sur ce téléphone. Générez-en un nouveau avant de le partager.',
      );
      return;
    }
    try {
      await Share.share({
        title: `Code de réception ${delivery.reference}`,
        message:
          `Bonjour ${delivery.destinataire_nom},\n\n` +
          `Votre code de réception Wona pour la livraison ${delivery.reference} est : ${pin}\n\n` +
          'Donnez ce code au livreur uniquement après avoir reçu et vérifié votre colis. ' +
          "Vous n’avez pas besoin d’installer l’application Wona.",
      });
    } catch {
      Alert.alert('Partage interrompu', 'Le PIN n’a pas été partagé.');
    }
  };

  if (!delivery) {
    return (
      <View style={styles.container}>
        <TopBar title="Suivi" onBack={() => navigation.goBack()} />
        <Text style={styles.loading}>Chargement de la course…</Text>
      </View>
    );
  }

  const driver = delivery.livreur_detail;
  const canCancel = delivery.peut_annuler && motif.trim().length >= 3;
  const ended = TERMINAL_STATUSES.includes(delivery.statut);

  return (
    <View style={styles.container}>
      <TopBar
        title={delivery.reference}
        onBack={() => navigation.goBack()}
        rightIcon="refresh"
        onRightPress={() => load().catch(() => {})}
      />
      <KeyboardScroll contentContainerStyle={styles.content}>
        <WonaMap points={points} style={styles.map} />
        <View style={styles.statusCard}>
          <View style={styles.statusTop}>
            <Text style={styles.statusLabel}>{delivery.statut_label}</Text>
            <Text style={styles.statusDate}>{dateTime(delivery.date_creation)}</Text>
          </View>
          <View style={styles.progressTrack}>
            <View style={[styles.progress, { width: `${STATUS_PROGRESS[delivery.statut] * 100}%` }]} />
          </View>
          <Text style={styles.routeText}>{delivery.adresse_depart}</Text>
          <MaterialCommunityIcons name="dots-vertical" size={18} color={colors.textTertiary} />
          <Text style={styles.routeText}>{delivery.adresse_arrivee}</Text>
        </View>

        {driver ? (
          <View style={styles.driverCard}>
            <View style={styles.avatar}>
              <MaterialCommunityIcons name="account" size={28} color={colors.white} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.driverName}>{driver.nom || 'Livreur Wona'}</Text>
              <Text style={styles.driverMeta}>
                ★ {driver.note_moyenne} · {driver.moyen_transport}
              </Text>
            </View>
            <Pressable
              style={styles.iconButton}
              onPress={() => navigation.navigate('CourseMessages', { courseId: delivery.id })}
            >
              <MaterialCommunityIcons name="chat-outline" size={20} color={colors.ink} />
            </Pressable>
            <Pressable
              style={[styles.iconButton, { backgroundColor: colors.primaryDeep }]}
              onPress={() => Linking.openURL(`tel:${driver.telephone}`).catch(() => {})}
            >
              <MaterialCommunityIcons name="phone" size={20} color={colors.white} />
            </Pressable>
          </View>
        ) : (
          <View style={styles.waiting}>
            <MaterialCommunityIcons name="radar" size={24} color={colors.primaryDeep} />
            <Text style={styles.waitingText}>La demande est visible par les livreurs validés.</Text>
          </View>
        )}

        {(delivery.statut === 'acceptee' && delivery.livreur) || delivery.paiement_confirme_le ? (
          <PaymentCard delivery={delivery} onPaid={reload} />
        ) : null}

        <View style={styles.moneyCard}>
          <View>
            <Text style={styles.moneyLabel}>Prix de livraison</Text>
            <Text style={styles.moneyValue}>{money(delivery.prix_livraison)}</Text>
          </View>
          <View style={styles.moneyDivider} />
          <View>
            <Text style={styles.moneyLabel}>À récupérer</Text>
            <Text style={styles.moneyValue}>{money(delivery.montant_a_recuperer)}</Text>
          </View>
        </View>

        {!ended ? (
          <View style={styles.pinCard}>
            <View style={styles.pinHeader}>
              <View style={{ flex: 1 }}>
                <Text style={styles.pinLabel}>PIN RÉSERVÉ AU DESTINATAIRE</Text>
                <Text style={styles.pinValue}>{pin || `••${delivery.code_pin_apercu}`}</Text>
              </View>
              <View style={styles.pinActions}>
                <Pressable
                  style={[styles.pinAction, !pin && styles.pinActionDisabled]}
                  disabled={!pin}
                  onPress={() => void sharePin()}
                  accessibilityLabel="Partager le PIN au destinataire"
                >
                  <MaterialCommunityIcons name="share-variant" size={21} color={colors.white} />
                  <Text style={styles.pinActionText}>Partager</Text>
                </Pressable>
                <Pressable
                  style={styles.pinRegenerate}
                  onPress={regeneratePin}
                  accessibilityLabel="Générer un nouveau PIN"
                >
                  <MaterialCommunityIcons name="refresh" size={22} color={colors.white} />
                </Pressable>
              </View>
            </View>
            <View style={styles.pinNotice}>
              <MaterialCommunityIcons
                name="shield-check-outline"
                size={18}
                color={colors.primaryLight}
              />
              <Text style={styles.pinHelp}>
                Envoyez ce code au destinataire par WhatsApp, SMS ou tout autre réseau. Il
                n’a pas besoin de Wona et ne doit donner le PIN au livreur qu’après la remise.
              </Text>
            </View>
            {!pin ? (
              <Pressable style={styles.missingPin} onPress={regeneratePin}>
                <Text style={styles.missingPinText}>Générer un nouveau PIN complet</Text>
              </Pressable>
            ) : null}
          </View>
        ) : null}

        {delivery.statut === 'arrive_retrait' && !delivery.remise_confirmee_par_vendeur ? (
          <Button
            label="Confirmer la remise au livreur"
            icon="package-variant-closed-check"
            loading={loading}
            onPress={() =>
              execute(
                () => deliveryApi.confirmHandoff(delivery.id),
                'Le livreur peut maintenant déclarer le colis récupéré.',
              )
            }
          />
        ) : null}

        {delivery.statut === 'livree' ? (
          <Button
            label="Noter le livreur"
            icon="star-outline"
            onPress={() =>
              navigation.navigate('VendeurConfirmationNotation', { courseId: delivery.id })
            }
          />
        ) : null}

        {delivery.peut_annuler ? (
          <View style={styles.dangerCard}>
            <Text style={styles.dangerTitle}>Annuler avant la récupération</Text>
            <TextInput
              style={styles.reasonInput}
              value={motif}
              onChangeText={setMotif}
              placeholder="Motif obligatoire"
              placeholderTextColor={colors.textTertiary}
            />
            <Button
              label="Annuler la course"
              variant="danger"
              disabled={!canCancel}
              loading={loading}
              onPress={() =>
                Alert.alert('Confirmer l’annulation', 'Cette action sera enregistrée.', [
                  { text: 'Retour', style: 'cancel' },
                  {
                    text: 'Annuler la course',
                    style: 'destructive',
                    onPress: () => execute(() => deliveryApi.cancel(delivery.id, motif)),
                  },
                ])
              }
            />
          </View>
        ) : null}

        {!ended ? (
          <Button
            label="Signaler un problème"
            variant="ghost"
            icon="alert-outline"
            onPress={() =>
              Alert.alert('Signaler cette course ?', 'Le dossier sera transmis à l’administration.', [
                { text: 'Retour', style: 'cancel' },
                {
                  text: 'Signaler',
                  style: 'destructive',
                  onPress: () =>
                    deliveryApi
                      .report(
                        delivery.id,
                        'autre',
                        motif.trim() || 'Problème signalé depuis l’application vendeur.',
                      )
                      .then(load)
                      .catch((error) =>
                        Alert.alert('Signalement impossible', error instanceof Error ? error.message : 'Réessayez.'),
                      ),
                },
              ])
            }
          />
        ) : null}
      </KeyboardScroll>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.canvas },
  content: { padding: spacing.md, paddingBottom: 48, gap: 14 },
  loading: { textAlign: 'center', marginTop: 60, fontFamily: fonts.regular, color: colors.textSecondary },
  map: { height: 250, borderRadius: radii.xl, overflow: 'hidden' },
  statusCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl - 4,
    padding: spacing.md,
    gap: 10,
    borderWidth: 1,
    borderColor: '#F3E8DF',
    ...shadow.soft,
  },
  statusTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  statusLabel: { fontFamily: fonts.extrabold, fontSize: 18, letterSpacing: -0.3, color: colors.primaryText },
  statusDate: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary },
  progressTrack: { height: 6, borderRadius: 3, backgroundColor: '#EFE6DE', overflow: 'hidden' },
  progress: { height: 6, borderRadius: 3, backgroundColor: colors.primary },
  routeText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  driverCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: colors.white,
    borderRadius: radii.xl - 4,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: '#F3E8DF',
    ...shadow.soft,
  },
  avatar: {
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: colors.ink,
    alignItems: 'center',
    justifyContent: 'center',
  },
  driverName: { fontFamily: fonts.bold, fontSize: 17, color: colors.ink },
  driverMeta: { fontFamily: fonts.regular, fontSize: 13, color: colors.textSecondary, marginTop: 2 },
  iconButton: {
    width: 46,
    height: 46,
    borderRadius: 23,
    backgroundColor: colors.surfaceHigh,
    alignItems: 'center',
    justifyContent: 'center',
  },
  waiting: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    padding: spacing.md,
    borderRadius: radii.xl - 4,
    backgroundColor: colors.surface,
  },
  waitingText: { flex: 1, fontFamily: fonts.medium, fontSize: 14, lineHeight: 20, color: colors.primaryText },
  moneyCard: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    alignItems: 'center',
    backgroundColor: colors.white,
    borderRadius: radii.xl - 4,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: '#F3E8DF',
  },
  moneyDivider: { height: 36, width: 1, backgroundColor: colors.outline },
  moneyLabel: { fontFamily: fonts.regular, fontSize: 12, color: colors.textSecondary },
  moneyValue: { fontFamily: fonts.extrabold, fontSize: 17, color: colors.ink, marginTop: 2 },
  pinCard: {
    backgroundColor: colors.ink,
    borderRadius: radii.xl - 4,
    padding: 18,
    gap: 14,
    ...shadow.float,
  },
  pinHeader: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  pinLabel: { fontFamily: fonts.semibold, fontSize: 13, color: colors.primaryLight },
  pinValue: { fontFamily: fonts.extrabold, fontSize: 32, letterSpacing: 8, color: colors.white, marginTop: 2 },
  pinActions: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  pinAction: {
    minHeight: 44,
    borderRadius: radii.full,
    backgroundColor: colors.primaryDeep,
    paddingHorizontal: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  pinActionDisabled: { opacity: 0.4 },
  pinActionText: { fontFamily: fonts.bold, color: colors.white, fontSize: 13 },
  pinRegenerate: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(255,255,255,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.18)',
  },
  pinNotice: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.xs,
    backgroundColor: 'rgba(255,255,255,0.08)',
    borderRadius: radii.md,
    padding: spacing.sm,
  },
  pinHelp: { flex: 1, fontFamily: fonts.regular, fontSize: 12, lineHeight: 18, color: '#D9CCC2' },
  missingPin: {
    alignSelf: 'flex-start',
    paddingVertical: 5,
  },
  missingPinText: { fontFamily: fonts.bold, color: colors.primaryLight, fontSize: 13 },
  dangerCard: {
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.errorBg,
    borderRadius: radii.xl - 4,
    padding: spacing.md,
    gap: spacing.sm,
  },
  dangerTitle: { fontFamily: fonts.bold, fontSize: 15, color: colors.error },
  reasonInput: {
    height: 50,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.outline,
    backgroundColor: colors.surfaceLow,
    paddingHorizontal: spacing.md,
    fontFamily: fonts.regular,
    fontSize: 15,
    color: colors.ink,
  },
});
