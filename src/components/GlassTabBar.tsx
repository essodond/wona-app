import React from 'react';
import type { BottomTabBarProps } from '@react-navigation/bottom-tabs';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import GlassSurface from './GlassSurface';
import { colors, fonts, gradients, shadow } from '../theme';

const BAR_HEIGHT = 66;

export default function GlassTabBar({ state, descriptors, navigation }: BottomTabBarProps) {
  const insets = useSafeAreaInsets();
  const narrow = state.routes.length <= 3;

  return (
    <View
      pointerEvents="box-none"
      style={[
        styles.wrapper,
        { bottom: Math.max(insets.bottom, 14) + 4, paddingHorizontal: narrow ? 44 : 20 },
      ]}
    >
      <View style={[styles.shadowBox, shadow.float]}>
        <GlassSurface radius={BAR_HEIGHT / 2} style={styles.track}>
          {state.routes.map((route, index) => {
            const { options } = descriptors[route.key];
            const focused = state.index === index;
            const label =
              typeof options.tabBarLabel === 'string'
                ? options.tabBarLabel
                : typeof options.title === 'string'
                  ? options.title
                  : route.name;
            const color = focused ? colors.white : '#4A3A30';

            const onPress = () => {
              const event = navigation.emit({
                type: 'tabPress',
                target: route.key,
                canPreventDefault: true,
              });
              if (!focused && !event.defaultPrevented) {
                navigation.navigate(route.name, route.params);
              }
            };

            const onLongPress = () => {
              navigation.emit({ type: 'tabLongPress', target: route.key });
            };

            return (
              <Pressable
                key={route.key}
                accessibilityRole="tab"
                accessibilityState={focused ? { selected: true } : {}}
                accessibilityLabel={options.tabBarAccessibilityLabel ?? label}
                testID={options.tabBarButtonTestID}
                onPress={onPress}
                onLongPress={onLongPress}
                style={({ pressed }) => [
                  styles.item,
                  focused && styles.itemActive,
                  pressed && styles.pressed,
                ]}
              >
                {focused ? (
                  <LinearGradient
                    colors={gradients.lens}
                    start={{ x: 0.15, y: 0 }}
                    end={{ x: 0.85, y: 1 }}
                    style={styles.lens}
                  >
                    <View style={styles.lensHighlight} />
                  </LinearGradient>
                ) : null}
                {options.tabBarIcon?.({ focused, color, size: 22 })}
                <Text
                  numberOfLines={1}
                  style={[styles.label, { color }, focused && styles.labelActive]}
                >
                  {label}
                </Text>
              </Pressable>
            );
          })}
        </GlassSurface>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    position: 'absolute',
    left: 0,
    right: 0,
  },
  shadowBox: {
    borderRadius: BAR_HEIGHT / 2,
  },
  track: {
    height: BAR_HEIGHT,
    padding: 6,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  item: {
    flex: 1,
    height: 54,
    borderRadius: 27,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  itemActive: {
    flex: 1.3,
    ...shadow.button,
  },
  lens: {
    ...StyleSheet.absoluteFill,
    borderRadius: 27,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.7)',
    overflow: 'hidden',
  },
  lensHighlight: {
    position: 'absolute',
    top: 1,
    left: 14,
    right: 14,
    height: 1.5,
    borderRadius: 1,
    backgroundColor: 'rgba(255,255,255,0.75)',
  },
  label: {
    fontFamily: fonts.semibold,
    fontSize: 11,
    lineHeight: 14,
  },
  labelActive: {
    fontFamily: fonts.bold,
  },
  pressed: {
    transform: [{ scale: 0.95 }],
  },
});
