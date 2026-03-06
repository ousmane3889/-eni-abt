// Charger .env depuis le dossier mobile pour que les variables soient toujours lues (même si on lance depuis la racine).
const path = require('path');
require('dotenv').config({ path: path.join(__dirname, '.env') });

const apiUrl = (process.env.EXPO_PUBLIC_API_URL || '').trim() || 'http://192.168.1.8';
const firebaseApiKey = (process.env.EXPO_PUBLIC_FIREBASE_API_KEY || '').trim();
const firebaseAuthDomain = (process.env.EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN || '').trim();
const firebaseProjectId = (process.env.EXPO_PUBLIC_FIREBASE_PROJECT_ID || '').trim();
const googleWebClientId = (process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID || '').trim();
const googleRedirectUri = (process.env.EXPO_PUBLIC_GOOGLE_REDIRECT_URI || '').trim();

module.exports = {
  expo: {
    name: 'ENI-ABT SmartGuide',
    slug: 'eni-abt-smartguide',
    version: '1.0.0',
    orientation: 'portrait',
    icon: './assets/icon.png',
    scheme: 'eniabt',
    userInterfaceStyle: 'automatic',
    newArchEnabled: true,
    splash: {
      image: './assets/splash-icon.png',
      resizeMode: 'contain',
      backgroundColor: '#161a22',
    },
    ios: {
      supportsTablet: true,
      bundleIdentifier: 'com.eniabt.smartguide',
    },
    android: {
      adaptiveIcon: {
        foregroundImage: './assets/adaptive-icon.png',
        backgroundColor: '#161a22',
      },
      package: 'com.eniabt.smartguide',
      usesCleartextTraffic: true,
    },
    plugins: ['expo-router', 'expo-secure-store', 'expo-asset'],
    extra: {
      apiUrl,
      firebaseApiKey,
      firebaseAuthDomain,
      firebaseProjectId,
      googleWebClientId,
      googleRedirectUri: googleRedirectUri || undefined,
    },
  },
};
