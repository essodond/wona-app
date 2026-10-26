import { Platform } from 'react-native';

export const colors = {
  primary: '#E8791E',
  primaryDark: '#974800',
  primaryDeep: '#C8590B',
  primaryLight: '#FFB688',
  primaryText: '#A84F00',
  primarySoft: '#FFF1E6',
  background: '#FFFFFF',
  canvas: '#F8F4F0',
  surface: '#FFF6EF',
  surfaceLow: '#FAF7F4',
  surfaceHigh: '#F6F1EC',
  card: '#FFFFFF',
  ink: '#1A1410',
  inkSoft: '#2A1D15',
  textPrimary: '#1A1410',
  textSecondary: '#6A5A50',
  textTertiary: '#8A7A70',
  outline: '#EFE4DA',
  outlineLight: 'rgba(26,20,16,0.08)',
  white: '#FFFFFF',
  black: '#000000',
  success: '#1F7A3F',
  successBright: '#4CD07D',
  successBg: '#E6F6EC',
  error: '#BA1A1A',
  errorBg: '#FFE5E1',
  tertiary: '#006494',
  tertiaryBg: '#E2F1FB',
  secondaryContainer: '#F6F1EC',
  overlay: 'rgba(26,20,16,0.4)',
  glassFill: 'rgba(255,255,255,0.62)',
  glassBorder: 'rgba(255,255,255,0.9)',
};

/** Dégradés « verre orange » partagés (bouton principal, lentille de la barre). */
export const gradients = {
  primary: ['#EE8A2E', '#C8590B'] as const,
  lens: ['rgba(255,170,96,0.96)', 'rgba(214,96,14,0.97)'] as const,
  night: ['#2A1D15', '#140E0A'] as const,
  peach: ['#FFF4EB', '#FFFFFF'] as const,
};

export const fonts = {
  regular: 'BeVietnamPro_400Regular',
  medium: 'BeVietnamPro_500Medium',
  semibold: 'BeVietnamPro_600SemiBold',
  bold: 'BeVietnamPro_700Bold',
  extrabold: 'BeVietnamPro_800ExtraBold',
};

export const spacing = {
  base: 4,
  xs: 8,
  sm: 12,
  md: 16,
  lg: 24,
  xl: 32,
  container: 20,
};

export const radii = {
  sm: 10,
  md: 14,
  lg: 20,
  xl: 28,
  sheet: 34,
  full: 999,
};

/** Hauteur réservée en bas des écrans à onglets, sous la barre flottante. */
export const TAB_BAR_SPACE = 112;

export const typography = {
  largeTitle: { fontFamily: fonts.extrabold, fontSize: 30, letterSpacing: -0.9, color: colors.textPrimary },
  headlineLg: { fontFamily: fonts.extrabold, fontSize: 26, letterSpacing: -0.7, color: colors.textPrimary },
  headlineMd: { fontFamily: fonts.bold, fontSize: 20, letterSpacing: -0.4, color: colors.textPrimary },
  title: { fontFamily: fonts.bold, fontSize: 17, letterSpacing: -0.2, color: colors.textPrimary },
  bodyLg: { fontFamily: fonts.regular, fontSize: 16, color: colors.textPrimary },
  bodyMd: { fontFamily: fonts.regular, fontSize: 14, color: colors.textSecondary },
  labelBold: { fontFamily: fonts.bold, fontSize: 12, color: colors.textSecondary },
  labelMd: { fontFamily: fonts.medium, fontSize: 12, color: colors.textSecondary },
};

export const shadow = {
  soft: Platform.select({
    ios: { shadowColor: '#492208', shadowOffset: { width: 0, height: 6 }, shadowOpacity: 0.08, shadowRadius: 16 },
    default: { elevation: 3 },
  })!,
  float: Platform.select({
    ios: { shadowColor: '#492208', shadowOffset: { width: 0, height: 12 }, shadowOpacity: 0.16, shadowRadius: 24 },
    default: { elevation: 12 },
  })!,
  button: Platform.select({
    ios: { shadowColor: '#C8590B', shadowOffset: { width: 0, height: 10 }, shadowOpacity: 0.32, shadowRadius: 18 },
    default: { elevation: 6 },
  })!,
};
