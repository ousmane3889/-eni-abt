/**
 * Thème ENI-ABT – aligné sur theme.css du frontend web
 */
export const dark = {
  bg: '#0f1115',
  surface: '#161a22',
  surface2: '#1b202b',
  surface3: '#121622',
  border: '#2b3140',
  text: '#e6e6e6',
  textInverse: '#1a1d24',
  muted: '#aab2c4',
  primary: '#2e5ee5',
  primaryStrong: '#4b6eeb',
  success: '#10b981',
  danger: '#ef4444',
  warning: '#f0a43a',
  heroOverlay: 'rgba(0, 0, 0, 0.4)',
};

export const light = {
  bg: '#e7ecf3',
  surface: '#f0f3f8',
  surface2: '#e2e8f2',
  surface3: '#d4dce8',
  border: '#c5cedb',
  text: '#2f3544',
  textInverse: '#fff',
  muted: '#6b7280',
  primary: '#2e5ee5',
  primaryStrong: '#234bc7',
  success: '#10b981',
  danger: '#ef4444',
  warning: '#f0a43a',
  heroOverlay: 'rgba(255, 255, 255, 0.08)',
};

export type ThemeColors = typeof dark;
