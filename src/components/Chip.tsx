import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { colors, fonts, radii, spacing } from '../theme';

type Props = {
  label: string;
  variant?: 'default' | 'active' | 'success' | 'error' | 'outline';
  small?: boolean;
};

export default function Chip({ label, variant = 'default', small }: Props) {
  return (
    <View
      style={[
        styles.base,
        small && { paddingVertical: 3, paddingHorizontal: spacing.xs },
        variant === 'default' && { backgroundColor: colors.primarySoft },
        variant === 'active' && { backgroundColor: colors.ink },
        variant === 'success' && { backgroundColor: colors.successBg },
        variant === 'error' && { backgroundColor: colors.errorBg },
        variant === 'outline' && { backgroundColor: 'transparent', borderWidth: 1, borderColor: colors.outline },
      ]}
    >
      <Text
        style={[
          styles.label,
          variant === 'default' && { color: colors.primaryText },
          variant === 'active' && { color: colors.white },
          variant === 'success' && { color: colors.success },
          variant === 'error' && { color: colors.error },
        ]}
      >
        {label}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  base: {
    paddingVertical: 6,
    paddingHorizontal: spacing.sm,
    borderRadius: radii.sm,
    alignSelf: 'flex-start',
  },
  label: {
    fontFamily: fonts.bold,
    fontSize: 12,
    color: colors.textPrimary,
  },
});
