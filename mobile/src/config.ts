/**
 * Config centralisée : extra (app.config.js) + process.env (injection Expo au build).
 * Garantit que les variables sont lues même si une seule source est remplie.
 */
import Constants from 'expo-constants';

const extra = (Constants.expoConfig?.extra ?? {}) as Record<string, string | undefined>;
const env = typeof process !== 'undefined' ? (process as unknown as { env?: Record<string, string> }).env : undefined;

function fromExtraOrEnv(extraKey: string, envKey: string): string {
  const v = extra[extraKey] ?? env?.[envKey];
  return (v && String(v).trim()) || '';
}

export const config = {
  get apiUrl() {
    return fromExtraOrEnv('apiUrl', 'EXPO_PUBLIC_API_URL') || 'http://192.168.1.8';
  },
  get firebaseApiKey() {
    return fromExtraOrEnv('firebaseApiKey', 'EXPO_PUBLIC_FIREBASE_API_KEY');
  },
  get firebaseAuthDomain() {
    return fromExtraOrEnv('firebaseAuthDomain', 'EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN');
  },
  get firebaseProjectId() {
    return fromExtraOrEnv('firebaseProjectId', 'EXPO_PUBLIC_FIREBASE_PROJECT_ID');
  },
  get googleWebClientId() {
    return fromExtraOrEnv('googleWebClientId', 'EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID');
  },
  get googleRedirectUri() {
    return fromExtraOrEnv('googleRedirectUri', 'EXPO_PUBLIC_GOOGLE_REDIRECT_URI');
  },
};
