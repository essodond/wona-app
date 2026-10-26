import React, { useState } from 'react';
import {
  Alert,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import type { RootStackParamList } from '../../navigation/types';
import { colors, fonts, shadow, spacing } from '../../theme';
import GlassSurface from '../../components/GlassSurface';
import TopBar from '../../components/TopBar';
import Button from '../../components/Button';
import { useAuth } from '../../context/AuthContext';
import KeyboardScroll from '../../components/KeyboardScroll';

type Props = NativeStackScreenProps<RootStackParamList, 'Connexion'>;

const formatPhone = (value: string) => value.replace(/(\d{2})(?=\d)/g, '$1 ').trim();

export default function ConnexionScreen({ navigation, route }: Props) {
  const { requestOtp } = useAuth();
  const [phone, setPhone] = useState('');
  const [loading, setLoading] = useState(false);
  const [focused, setFocused] = useState(false);
  const isValid = phone.length === 8;

  const handleSubmit = async () => {
    if (!isValid || loading) return;
    setLoading(true);
    try {
      const developmentCode = await requestOtp(phone, route.params.role);
      navigation.navigate('OTP', {
        role: route.params.role,
        phone,
        developmentCode,
      });
    } catch (error) {
      Alert.alert('Code non envoyé', error instanceof Error ? error.message : 'Réessayez.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={styles.container}>
      <View pointerEvents="none" style={styles.haloLeft} />
      <View pointerEvents="none" style={styles.haloRight} />
      <TopBar showBack onBack={() => navigation.goBack()} transparent />
      <KeyboardScroll contentContainerStyle={styles.content}>
        <View style={styles.hero}>
          <GlassSurface radius={24} style={styles.logo}>
            <Text style={styles.logoText}>W</Text>
          </GlassSurface>
          <Text style={styles.title}>Vos colis livrés,{'\n'}en toute confiance.</Text>
          <Text style={styles.subtitle}>
            Entrez votre numéro togolais pour recevoir un code par SMS.
          </Text>
        </View>

        <GlassSurface radius={34} style={styles.form}>
          <Text style={styles.label}>Numéro de téléphone</Text>
          <View style={[styles.inputRow, focused && styles.inputRowFocused]}>
            <Text style={styles.prefix}>+228</Text>
            <View style={styles.divider} />
            <TextInput
              style={styles.input}
              placeholder="90 00 00 00"
              placeholderTextColor={colors.textTertiary}
              keyboardType="number-pad"
              maxLength={11}
              value={formatPhone(phone)}
              onChangeText={(value) => setPhone(value.replace(/\D/g, '').slice(0, 8))}
              onFocus={() => setFocused(true)}
              onBlur={() => setFocused(false)}
              textContentType="telephoneNumber"
              accessibilityLabel="Numéro de téléphone"
            />
          </View>
          <Button
            label="Recevoir le code"
            icon="arrow-right"
            onPress={handleSubmit}
            disabled={!isValid}
            loading={loading}
          />
          <Text style={styles.legal}>
            En continuant, vous acceptez les conditions d’utilisation et la politique de
            confidentialité de Wona.
          </Text>
        </GlassSurface>
      </KeyboardScroll>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
  haloLeft: {
    position: 'absolute',
    top: -150,
    left: -130,
    width: 440,
    height: 440,
    borderRadius: 220,
    backgroundColor: 'rgba(255,160,90,0.38)',
  },
  haloRight: {
    position: 'absolute',
    top: 140,
    right: -170,
    width: 360,
    height: 360,
    borderRadius: 180,
    backgroundColor: 'rgba(232,121,30,0.22)',
  },
  content: {
    flexGrow: 1,
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.lg,
    justifyContent: 'space-between',
  },
  hero: { paddingHorizontal: spacing.sm, paddingTop: spacing.lg, gap: 14 },
  logo: { width: 72, height: 72, alignItems: 'center', justifyContent: 'center' },
  logoText: { fontFamily: fonts.extrabold, fontSize: 32, letterSpacing: -1.5, color: colors.primaryDeep },
  title: {
    fontFamily: fonts.extrabold,
    fontSize: 34,
    lineHeight: 40,
    letterSpacing: -1.1,
    color: colors.ink,
    marginTop: spacing.sm,
  },
  subtitle: { fontFamily: fonts.regular, fontSize: 16, lineHeight: 24, color: '#5A4A40' },
  form: { padding: 18, paddingTop: 22, gap: 16, ...shadow.float },
  label: { fontFamily: fonts.semibold, fontSize: 13, color: '#5A4A40', marginBottom: -8 },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'center',
    height: 60,
    borderRadius: 20,
    backgroundColor: colors.white,
    borderWidth: 1.5,
    borderColor: colors.outline,
    paddingHorizontal: spacing.md,
  },
  inputRowFocused: { borderColor: colors.primary },
  prefix: { fontFamily: fonts.bold, fontSize: 17, color: colors.ink },
  divider: { width: 1, height: 28, backgroundColor: colors.outline, marginHorizontal: spacing.sm },
  input: { flex: 1, height: 56, fontFamily: fonts.semibold, fontSize: 18, letterSpacing: 0.5, color: colors.ink },
  legal: {
    fontFamily: fonts.regular,
    fontSize: 12,
    lineHeight: 18,
    color: '#5A4A40',
    textAlign: 'center',
  },
});
