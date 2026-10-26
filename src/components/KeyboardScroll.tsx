import React, { forwardRef } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  ScrollViewProps,
  StyleProp,
  StyleSheet,
  ViewStyle,
} from 'react-native';
import type { ScrollViewInstance } from 'react-native';

type Props = ScrollViewProps & {
  /** Style du conteneur extérieur (celui qui se réduit quand le clavier s'ouvre). */
  containerStyle?: StyleProp<ViewStyle>;
  /** Hauteur fixe au-dessus du conteneur que le clavier ne doit pas compter (rarement utile). */
  keyboardOffset?: number;
};

/**
 * Zone défilante qui reste utilisable avec le clavier ouvert :
 * - l'espace se réduit au-dessus du clavier, on peut donc faire défiler jusqu'aux champs cachés ;
 * - un glissement ou un toucher en dehors d'un champ ferme le clavier ;
 * - les boutons restent cliquables du premier coup même clavier ouvert.
 */
const KeyboardScroll = forwardRef<ScrollViewInstance, Props>(function KeyboardScroll(
  { containerStyle, keyboardOffset = 0, children, ...scrollProps },
  ref,
) {
  return (
    <KeyboardAvoidingView
      style={[styles.flex, containerStyle]}
      behavior="padding"
      keyboardVerticalOffset={keyboardOffset}
    >
      <ScrollView
        ref={ref}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode={Platform.OS === 'ios' ? 'interactive' : 'on-drag'}
        showsVerticalScrollIndicator={false}
        {...scrollProps}
      >
        {children}
      </ScrollView>
    </KeyboardAvoidingView>
  );
});

export default KeyboardScroll;

const styles = StyleSheet.create({
  flex: { flex: 1 },
});
