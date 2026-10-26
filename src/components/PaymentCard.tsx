import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import type { Delivery, DeliveryPayment, MobileMoneyOperator } from '../types/api';
import { deliveryApi, isNetworkError, newIdempotencyKey } from '../services/api';
import { money } from '../utils/format';
import { colors, fonts, radii, spacing } from '../theme';
import Button from './Button';

const OPERATORS: [MobileMoneyOperator, string][] = [
  ['mixx', 'Mixx by Yas'],
  ['flooz', 'Flooz'],
];
const POLL_MS = 5000;

type Props = {
  delivery: Delivery;
  /** Rafraîchit la course une fois le paiement confirmé. */
  onPaid: () => void;
};

/**
 * Paiement de la course par le vendeur (décision D-01) : après acceptation,
 * le vendeur paie prix + frais par Mobile Money via Wona. La confirmation
 * vient toujours du serveur, jamais de l'application.
 */
export default function PaymentCard({ delivery, onPaid }: Props) {
  const [payment, setPayment] = useState<DeliveryPayment | null>(null);
  const [operator, setOperator] = useState<MobileMoneyOperator>('mixx');
  const [phone, setPhone] = useState('');
  const [sending, setSending] = useState(false);
  const [loadError, setLoadError] = useState(false);
  // Une clé par tentative : un double appui ou une reprise réseau ne crée
  // jamais un second paiement.
  const attemptKey = useRef(newIdempotencyKey('paiement'));

  const latest = payment?.transactions.find((item) => item.type === 'paiement_vendeur');
  const pending = latest?.statut === 'initiee' || latest?.statut === 'en_attente';
  const paid = Boolean(payment?.paiement_confirme_le || delivery.paiement_confirme_le);

  const load = useCallback(async () => {
    try {
      const value = await deliveryApi.payment(delivery.id);
      setPayment(value);
      setLoadError(false);
      if (value.paiement_confirme_le) onPaid();
    } catch {
      setLoadError(true);
    }
  }, [delivery.id, onPaid]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    // Premier chargement en échec : nouvel essai régulier.
    if (payment) return;
    const interval = setInterval(() => void load(), POLL_MS * 2);
    return () => clearInterval(interval);
  }, [payment, load]);

  useEffect(() => {
    if (!pending) return;
    const interval = setInterval(() => void load(), POLL_MS);
    return () => clearInterval(interval);
  }, [pending, load]);

  useEffect(() => {
    // Autre opérateur ou autre numéro, sans paiement en cours : nouvelle demande.
    if (!pending) attemptKey.current = newIdempotencyKey('paiement');
  }, [operator, phone, pending]);

  useEffect(() => {
    // Tentative terminée sans succès : la suivante aura une nouvelle clé.
    if (latest && (latest.statut === 'echouee' || latest.statut === 'annulee')) {
      attemptKey.current = newIdempotencyKey('paiement');
    }
  }, [latest]);

  const pay = async () => {
    const digits = phone.replace(/\D/g, '');
    if (digits.length !== 8) {
      Alert.alert('Numéro incomplet', 'Saisissez le numéro Mobile Money à 8 chiffres.');
      return;
    }
    setSending(true);
    try {
      const value = await deliveryApi.pay(delivery.id, operator, digits, attemptKey.current);
      setPayment(value);
      if (value.paiement_confirme_le) onPaid();
    } catch (error) {
      if (isNetworkError(error)) {
        // La demande est peut-être partie : on relit l'état avant tout nouvel essai.
        Alert.alert(
          'Vérification en cours',
          'La connexion a été interrompue. Si une demande de paiement arrive sur votre téléphone, validez-la.',
        );
        void load();
      } else {
        Alert.alert('Paiement non lancé', error instanceof Error ? error.message : 'Réessayez.');
      }
    } finally {
      setSending(false);
    }
  };

  if (!payment) {
    return (
      <View style={styles.card}>
        {loadError ? (
          <>
            <Text style={styles.text}>Impossible de charger le paiement pour le moment.</Text>
            <Button label="Réessayer" icon="refresh" variant="secondary" onPress={() => void load()} />
          </>
        ) : (
          <ActivityIndicator color={colors.primaryDeep} />
        )}
      </View>
    );
  }

  const { montants } = payment;

  if (paid) {
    const refund = payment.transactions.find((item) => item.type === 'remboursement_vendeur');
    const payout = payment.transactions.find((item) => item.type === 'versement_livreur');
    let detail = `Le livreur recevra ${money(montants.net_livreur)} après la livraison.`;
    if (refund?.statut === 'confirmee') {
      detail = `Course annulée : ${money(refund.montant)} vous ont été remboursés.`;
    } else if (refund) {
      detail = 'Course annulée : remboursement en cours.';
    } else if (payout?.statut === 'confirmee') {
      detail = `Le livreur a reçu ${money(montants.net_livreur)}.`;
    }
    return (
      <View style={[styles.card, styles.paidCard]}>
        <MaterialCommunityIcons name="check-decagram" size={24} color={colors.primaryDeep} />
        <View style={{ flex: 1 }}>
          <Text style={styles.title}>Course payée</Text>
          <Text style={styles.text}>
            {money(montants.total_a_payer)} réglés. {detail}
          </Text>
        </View>
      </View>
    );
  }

  return (
    <View style={styles.card}>
      <Text style={styles.title}>Payer la course</Text>
      <Text style={styles.text}>Le livreur partira dès que votre paiement sera confirmé.</Text>
      <View style={styles.lines}>
        <Line label="Prix de livraison" value={money(montants.prix)} />
        <Line label="Frais de paiement" value={money(montants.frais)} />
        <Line label="Total à payer" value={money(montants.total_a_payer)} strong />
      </View>

      {pending ? (
        <View style={styles.pending}>
          <ActivityIndicator color={colors.primaryDeep} />
          <Text style={[styles.text, { flex: 1 }]}>
            Validez la demande de {money(latest?.montant)} sur votre téléphone ({latest?.operateur === 'flooz' ? 'Flooz' : 'Mixx'}).
            La page se met à jour toute seule.
          </Text>
        </View>
      ) : (
        <>
          {latest && (latest.statut === 'echouee' || latest.statut === 'annulee') ? (
            <Text style={styles.error}>
              Paiement non abouti{latest.message ? ` : ${latest.message}` : '.'} Vous pouvez réessayer.
            </Text>
          ) : null}
          <View style={styles.operators}>
            {OPERATORS.map(([value, label]) => (
              <Pressable
                key={value}
                style={[styles.operator, operator === value && styles.operatorActive]}
                onPress={() => setOperator(value)}
                accessibilityRole="radio"
                accessibilityState={{ selected: operator === value }}
              >
                <Text style={[styles.operatorText, operator === value && styles.operatorTextActive]}>
                  {label}
                </Text>
              </Pressable>
            ))}
          </View>
          <TextInput
            style={styles.input}
            value={phone}
            onChangeText={(value) => setPhone(value.replace(/\D/g, '').slice(0, 8))}
            keyboardType="number-pad"
            placeholder="Numéro Mobile Money (8 chiffres)"
            placeholderTextColor={colors.textTertiary}
            accessibilityLabel="Numéro Mobile Money qui paie la course"
          />
          <Button
            label={`Payer ${money(montants.total_a_payer)}`}
            icon="cellphone-check"
            loading={sending}
            disabled={sending}
            onPress={() => void pay()}
          />
        </>
      )}
    </View>
  );
}

function Line({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <View style={styles.line}>
      <Text style={[styles.text, strong && styles.strong]}>{label}</Text>
      <Text style={[styles.text, strong && styles.strong]}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.white,
    borderRadius: radii.xl - 4,
    padding: spacing.md,
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: '#F3E8DF',
  },
  paidCard: { flexDirection: 'row', alignItems: 'center', backgroundColor: colors.surface },
  title: { fontFamily: fonts.bold, fontSize: 16, color: colors.ink },
  text: { fontFamily: fonts.regular, fontSize: 14, lineHeight: 20, color: colors.textSecondary },
  strong: { fontFamily: fonts.bold, color: colors.ink },
  lines: { gap: 4, paddingVertical: 4 },
  line: { flexDirection: 'row', justifyContent: 'space-between' },
  pending: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  error: { fontFamily: fonts.medium, fontSize: 13, color: colors.error },
  operators: { flexDirection: 'row', gap: spacing.sm },
  operator: {
    flex: 1,
    minHeight: 44,
    borderRadius: radii.full,
    borderWidth: 1,
    borderColor: colors.outline,
    alignItems: 'center',
    justifyContent: 'center',
  },
  operatorActive: { backgroundColor: colors.primaryDeep, borderColor: colors.primaryDeep },
  operatorText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  operatorTextActive: { color: colors.white },
  input: {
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
