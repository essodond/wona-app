import React, { useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import type { DriverProfile, MobileMoneyOperator } from '../types/api';
import { driverApi } from '../services/api';
import { colors, radii, spacing } from '../theme';
import Button from './Button';

const OPERATORS: [MobileMoneyOperator, string][] = [
  ['mixx', 'Mixx by Yas'],
  ['flooz', 'Flooz'],
];

type Props = {
  profile: DriverProfile;
  onSaved: (profile: DriverProfile) => void;
};

/** Compte Mobile Money qui reçoit les paiements des courses du livreur. */
export default function MobileMoneyCard({ profile, onSaved }: Props) {
  const [editing, setEditing] = useState(!profile.numero_mobile_money);
  const [operator, setOperator] = useState<MobileMoneyOperator>(
    profile.operateur_mobile_money || 'mixx',
  );
  const [phone, setPhone] = useState(profile.numero_mobile_money.replace(/^\+228/, ''));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setEditing(!profile.numero_mobile_money);
    setPhone(profile.numero_mobile_money.replace(/^\+228/, ''));
    if (profile.operateur_mobile_money) setOperator(profile.operateur_mobile_money);
  }, [profile.numero_mobile_money, profile.operateur_mobile_money]);

  const save = async () => {
    if (phone.length !== 8) {
      Alert.alert('Numéro incomplet', 'Saisissez votre numéro Mobile Money à 8 chiffres.');
      return;
    }
    setSaving(true);
    try {
      const updated = await driverApi.updateProfile({
        operateur_mobile_money: operator,
        numero_mobile_money: phone,
      });
      onSaved(updated);
      setEditing(false);
    } catch (error) {
      Alert.alert('Compte non enregistré', error instanceof Error ? error.message : 'Réessayez.');
    } finally {
      setSaving(false);
    }
  };

  const confirmEdit = () => {
    if (!profile.numero_mobile_money) {
      setEditing(true);
      return;
    }
    Alert.alert(
      'Changer de compte ?',
      'Vos paiements seront suspendus jusqu’à la vérification du nouveau numéro par Wona.',
      [
        { text: 'Retour', style: 'cancel' },
        { text: 'Changer', onPress: () => setEditing(true) },
      ],
    );
  };

  return (
    <View style={styles.card}>
      <Text style={styles.title}>Compte de paiement</Text>
      {!editing ? (
        <>
          <View style={styles.row}>
            <MaterialCommunityIcons name="cellphone-arrow-down" size={22} color={colors.primary} />
            <Text style={styles.value}>
              {profile.operateur_mobile_money === 'flooz' ? 'Flooz' : 'Mixx by Yas'} ·{' '}
              {profile.numero_mobile_money}
            </Text>
          </View>
          <Text style={[styles.status, !profile.mobile_money_verifie && styles.statusPending]}>
            {profile.mobile_money_verifie
              ? 'Vérifié : vos courses y sont payées après chaque livraison.'
              : 'En attente de vérification par Wona : les paiements sont suspendus.'}
          </Text>
          <Pressable onPress={confirmEdit} accessibilityRole="button" style={styles.linkButton}>
            <Text style={styles.link}>Modifier le compte</Text>
          </Pressable>
        </>
      ) : (
        <>
          <Text style={styles.help}>
            Le prix de chaque course, moins la commission Wona, est versé sur ce numéro après la
            livraison.
          </Text>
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
            accessibilityLabel="Numéro Mobile Money qui reçoit vos paiements"
          />
          <Button
            label="Enregistrer"
            icon="content-save-outline"
            loading={saving}
            disabled={saving}
            onPress={() => void save()}
          />
          {profile.numero_mobile_money ? (
            <Pressable onPress={() => setEditing(false)} accessibilityRole="button" style={styles.linkButton}>
              <Text style={styles.link}>Annuler</Text>
            </Pressable>
          ) : null}
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.white,
    borderRadius: radii.lg,
    padding: spacing.md,
    gap: spacing.sm,
  },
  title: { fontSize: 16, fontWeight: '700', color: colors.textPrimary },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  value: { fontSize: 15, fontWeight: '600', color: colors.textPrimary },
  status: { fontSize: 13, lineHeight: 18, color: colors.success },
  statusPending: { color: colors.primary },
  link: { fontSize: 14, fontWeight: '700', color: colors.primary },
  linkButton: { minHeight: 44, justifyContent: 'center' },
  help: { fontSize: 13, lineHeight: 18, color: colors.textSecondary },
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
  operatorActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  operatorText: { fontSize: 14, fontWeight: '600', color: colors.textPrimary },
  operatorTextActive: { color: colors.white },
  input: {
    height: 50,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.outline,
    backgroundColor: colors.surfaceLow,
    paddingHorizontal: spacing.md,
    fontSize: 15,
    color: colors.textPrimary,
  },
});
