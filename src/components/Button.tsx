import React from 'react';
import {
  Pressable,
  Text,
  StyleSheet,
  ActivityIndicator,
  View,
  GestureResponderEvent,
} from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { colors, fonts, gradients, radii, shadow, spacing } from '../theme';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';

type Props = {
  label: string;
  onPress?: (e: GestureResponderEvent) => void;
  variant?: Variant;
  icon?: keyof typeof MaterialCommunityIcons.glyphMap;
  iconPosition?: 'left' | 'right';
  loading?: boolean;
  disabled?: boolean;
  fullWidth?: boolean;
  style?: any;
};

export default function Button({
  label,
  onPress,
  variant = 'primary',
  icon,
  iconPosition = 'right',
  loading,
  disabled,
  fullWidth = true,
  style,
}: Props) {
  const isPrimary = variant === 'primary';
  const contentColor = isPrimary
    ? colors.white
    : variant === 'danger'
      ? colors.error
      : variant === 'ghost'
        ? colors.primaryText
        : colors.ink;

  const iconNode = (side: 'left' | 'right') =>
    icon && iconPosition === side ? (
      <MaterialCommunityIcons
        name={icon}
        size={20}
        color={contentColor}
        style={side === 'left' ? { marginRight: spacing.xs } : { marginLeft: spacing.xs }}
      />
    ) : null;

  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      accessibilityRole="button"
      accessibilityState={{ disabled: !!(disabled || loading), busy: !!loading }}
      style={({ pressed }) => [
        styles.base,
        fullWidth && { width: '100%' },
        variant === 'secondary' && styles.secondary,
        variant === 'ghost' && styles.ghost,
        variant === 'danger' && styles.danger,
        isPrimary && shadow.button,
        pressed && { transform: [{ scale: 0.97 }] },
        (disabled || loading) && { opacity: 0.5 },
        style,
      ]}
    >
      {isPrimary ? (
        <LinearGradient colors={gradients.primary} style={styles.fill}>
          <View style={styles.highlight} />
        </LinearGradient>
      ) : null}
      {loading ? (
        <ActivityIndicator color={contentColor} />
      ) : (
        <View style={styles.row}>
          {iconNode('left')}
          <Text style={[styles.label, { color: contentColor }]}>{label}</Text>
          {iconNode('right')}
        </View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    height: 58,
    borderRadius: radii.full,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
  },
  fill: {
    ...StyleSheet.absoluteFill,
    borderRadius: radii.full,
    overflow: 'hidden',
  },
  highlight: {
    position: 'absolute',
    top: 1,
    left: 24,
    right: 24,
    height: 1,
    backgroundColor: 'rgba(255,255,255,0.45)',
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
  secondary: {
    backgroundColor: colors.surfaceHigh,
  },
  ghost: {
    backgroundColor: 'transparent',
  },
  danger: {
    backgroundColor: colors.errorBg,
  },
  label: {
    fontFamily: fonts.bold,
    fontSize: 16,
    letterSpacing: -0.2,
  },
});
