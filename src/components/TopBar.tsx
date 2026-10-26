import React from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import GlassSurface from './GlassSurface';
import { colors, fonts, spacing } from '../theme';

type Props = {
  title?: string;
  showBack?: boolean;
  onBack?: () => void;
  showBrand?: boolean;
  rightIcon?: keyof typeof MaterialCommunityIcons.glyphMap;
  onRightPress?: () => void;
  transparent?: boolean;
};

function GlassIconButton({
  icon,
  onPress,
  label,
}: {
  icon: keyof typeof MaterialCommunityIcons.glyphMap;
  onPress?: () => void;
  label: string;
}) {
  return (
    <Pressable
      onPress={onPress}
      hitSlop={6}
      accessibilityRole="button"
      accessibilityLabel={label}
      style={({ pressed }) => pressed && { transform: [{ scale: 0.94 }] }}
    >
      <GlassSurface radius={22} interactive style={styles.iconButton}>
        <MaterialCommunityIcons name={icon} size={22} color={colors.ink} />
      </GlassSurface>
    </Pressable>
  );
}

export default function TopBar({
  title,
  showBack = true,
  onBack,
  showBrand,
  rightIcon,
  onRightPress,
  transparent,
}: Props) {
  const insets = useSafeAreaInsets();
  return (
    <View
      style={[
        styles.container,
        { paddingTop: insets.top + spacing.xs },
        transparent && { backgroundColor: 'transparent' },
      ]}
    >
      <View style={styles.side}>
        {showBack && <GlassIconButton icon="chevron-left" onPress={onBack} label="Retour" />}
      </View>
      <View style={styles.center}>
        {title ? (
          <Text style={styles.title} numberOfLines={1}>
            {title}
          </Text>
        ) : showBrand ? (
          <Text style={styles.brand}>wona</Text>
        ) : null}
      </View>
      <View style={[styles.side, { alignItems: 'flex-end' }]}>
        {rightIcon && <GlassIconButton icon={rightIcon} onPress={onRightPress} label="Action" />}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.sm,
    backgroundColor: colors.background,
  },
  side: { width: 60, justifyContent: 'center' },
  center: { flex: 1, alignItems: 'center' },
  iconButton: {
    width: 44,
    height: 44,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: { fontFamily: fonts.bold, fontSize: 17, letterSpacing: -0.2, color: colors.ink },
  brand: { fontFamily: fonts.extrabold, fontSize: 22, letterSpacing: -0.8, color: colors.primaryDeep },
});
