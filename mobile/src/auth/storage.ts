import * as SecureStore from 'expo-secure-store';
import { AUTH_TOKEN_KEY, AUTH_EXPIRES_KEY } from '../api/config';

export async function getStoredToken(): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export async function setStoredAuth(token: string, expiresAt: string): Promise<void> {
  try {
    await SecureStore.setItemAsync(AUTH_TOKEN_KEY, token);
    await SecureStore.setItemAsync(AUTH_EXPIRES_KEY, expiresAt);
  } catch {
    // ignore
  }
}

export async function clearStoredAuth(): Promise<void> {
  try {
    await SecureStore.deleteItemAsync(AUTH_TOKEN_KEY);
    await SecureStore.deleteItemAsync(AUTH_EXPIRES_KEY);
  } catch {
    // ignore
  }
}

export async function getStoredExpires(): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(AUTH_EXPIRES_KEY);
  } catch {
    return null;
  }
}
