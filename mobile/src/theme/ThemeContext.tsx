import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { useColorScheme } from 'react-native';
import { dark, light, type ThemeColors } from './colors';

type ThemeMode = 'light' | 'dark' | 'system';

interface ThemeContextValue {
  mode: ThemeMode;
  setMode: (m: ThemeMode) => void;
  colors: ThemeColors;
  isDark: boolean;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const systemDark = useColorScheme() === 'dark';
  const [mode, setModeState] = useState<ThemeMode>('system');
  const isDark = mode === 'system' ? systemDark : mode === 'dark';
  const colors = useMemo(() => (isDark ? dark : light), [isDark]);
  const setMode = useCallback((m: ThemeMode) => setModeState(m), []);

  const value: ThemeContextValue = useMemo(
    () => ({ mode, setMode, colors, isDark }),
    [mode, setMode, colors, isDark]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider');
  return ctx;
}
