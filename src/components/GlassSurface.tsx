import React from 'react';
import { Platform, StyleProp, StyleSheet, View, ViewStyle } from 'react-native';
import { BlurView } from 'expo-blur';
import { GlassView, isGlassEffectAPIAvailable, isLiquidGlassAvailable } from 'expo-glass-effect';
import { colors } from '../theme';

// Verre liquide natif sur iOS 26+, flou iOS classique sinon, voile blanc sur Android.
const LIQUID_GLASS =
  Platform.OS === 'ios' && isGlassEffectAPIAvailable() && isLiquidGlassAvailable();

type Props = {
  children?: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  radius: number;
  interactive?: boolean;
};

export default function GlassSurface({ children, style, radius, interactive }: Props) {
  if (LIQUID_GLASS) {
    return (
      <GlassView
        glassEffectStyle="regular"
        colorScheme="light"
        isInteractive={interactive}
        style={[{ borderRadius: radius, overflow: 'hidden' }, style]}
      >
        {children}
      </GlassView>
    );
  }

  return (
    <View style={[styles.frame, { borderRadius: radius }, style]}>
      {Platform.OS === 'ios' ? (
        <BlurView
          intensity={60}
          tint="systemUltraThinMaterialLight"
          style={[StyleSheet.absoluteFill, { borderRadius: radius, overflow: 'hidden' }]}
        />
      ) : null}
      <View
        pointerEvents="none"
        style={[
          StyleSheet.absoluteFill,
          styles.veil,
          { borderRadius: radius },
          Platform.OS !== 'ios' && styles.veilOpaque,
        ]}
      />
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  frame: {
    borderWidth: 1,
    borderColor: colors.glassBorder,
  },
  veil: {
    backgroundColor: colors.glassFill,
    borderTopWidth: 1,
    borderTopColor: 'rgba(255,255,255,0.95)',
  },
  veilOpaque: {
    backgroundColor: 'rgba(255,255,255,0.94)',
  },
});
