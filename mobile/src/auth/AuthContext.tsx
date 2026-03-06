import React, { createContext, useCallback, useEffect, useRef, useState } from 'react';
import type { User } from '../types';
import * as authApi from '../api/auth';
import { REFRESH_BEFORE_MS } from '../api/config';
import { getFirebaseAuth } from './firebase';
import { signInWithGoogle } from './googleSignIn';
import {
  getStoredToken,
  setStoredAuth,
  clearStoredAuth,
  getStoredExpires,
} from './storage';

interface AuthState {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
}

interface AuthContextValue extends AuthState {
  login: (email: string, password: string) => Promise<{ error?: string }>;
  loginWithGoogle: () => Promise<{ error?: string }>;
  register: (body: { email: string; password: string; password_confirm: string; first_name?: string; last_name?: string }) => Promise<{ error?: string }>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

let refreshTimerId: ReturnType<typeof setTimeout> | null = null;

function stopRefreshTimer() {
  if (refreshTimerId) {
    clearTimeout(refreshTimerId);
    refreshTimerId = null;
  }
}

async function firebaseLoginThenVerify(email: string, password: string) {
  const auth = getFirebaseAuth();
  if (!auth) return { error: 'Firebase non configuré. Vérifiez EXPO_PUBLIC_FIREBASE_* dans .env' };
  const { signInWithEmailAndPassword } = await import('firebase/auth');
  const userCred = await signInWithEmailAndPassword(auth, email, password);
  const idToken = await userCred.user.getIdToken();
  const { data, error } = await authApi.verifyToken(idToken);
  if (error || !data?.user) return { error: error || 'Erreur vérification token' };
  return { token: idToken, user: data.user };
}

async function firebaseRegisterThenVerify(email: string, password: string, firstName?: string, lastName?: string) {
  const auth = getFirebaseAuth();
  if (!auth) return { error: 'Firebase non configuré. Vérifiez EXPO_PUBLIC_FIREBASE_* dans .env' };
  const { createUserWithEmailAndPassword } = await import('firebase/auth');
  const userCred = await createUserWithEmailAndPassword(auth, email, password);
  const idToken = await userCred.user.getIdToken();
  const { data, error } = await authApi.verifyToken(idToken);
  if (error || !data?.user) return { error: error || 'Erreur vérification token' };
  return { token: idToken, user: data.user };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    token: null,
    isLoading: true,
    isAuthenticated: false,
  });
  const mounted = useRef(true);

  const doRefresh = useCallback(async (token: string): Promise<boolean> => {
    const { data, error } = await authApi.refreshToken(token);
    if (!mounted.current) return false;
    if (error || !data?.token) return false;
    await setStoredAuth(data.token, data.expires_at ?? '');
    setState((s) => ({
      ...s,
      token: data.token ?? null,
      user: data.user ?? s.user,
      isAuthenticated: true,
    }));
    return true;
  }, []);

  const startRefreshTimer = useCallback(
    (expiresAt: string) => {
      stopRefreshTimer();
      const exp = new Date(expiresAt).getTime();
      const now = Date.now();
      let ms = exp - now - REFRESH_BEFORE_MS;
      if (ms <= 0) ms = 1000;
      refreshTimerId = setTimeout(async () => {
        refreshTimerId = null;
        const t = await getStoredToken();
        if (t && mounted.current) {
          const ok = await doRefresh(t);
          if (!ok) {
            await clearStoredAuth();
            if (mounted.current) setState((s) => ({ ...s, token: null, user: null, isAuthenticated: false }));
          }
        }
      }, ms);
    },
    [doRefresh]
  );

  const loadStoredAuth = useCallback(async () => {
    const token = await getStoredToken();
    const expiresStr = await getStoredExpires();
    if (!token) {
      setState((s) => ({ ...s, isLoading: false, token: null, user: null, isAuthenticated: false }));
      return;
    }
    const isExpired = expiresStr && new Date(expiresStr) <= new Date();
    if (isExpired) {
      const ok = await doRefresh(token);
      if (!ok) await clearStoredAuth();
      const newToken = ok ? await getStoredToken() : null;
      setState((s) => ({ ...s, isLoading: false, token: newToken, user: ok ? s.user : null, isAuthenticated: ok }));
      const newExp = await getStoredExpires();
      if (ok && newExp) startRefreshTimer(newExp);
      return;
    }
    const { data } = await authApi.getProfile(token);
    if (!mounted.current) return;
    setState((s) => ({
      ...s,
      isLoading: false,
      token,
      user: data?.user ?? null,
      isAuthenticated: !!data?.user,
    }));
    if (expiresStr) startRefreshTimer(expiresStr);
  }, [doRefresh, startRefreshTimer]);

  useEffect(() => {
    mounted.current = true;
    loadStoredAuth();
    return () => {
      mounted.current = false;
      stopRefreshTimer();
    };
  }, [loadStoredAuth]);

  const login = useCallback(async (email: string, password: string) => {
    try {
      const res = await firebaseLoginThenVerify(email.trim(), password);
      if (!mounted.current) return {};
      if ('error' in res) return { error: res.error };
      const { token: idToken, user } = res;
      const expiresAt = new Date(Date.now() + 55 * 60 * 1000).toISOString();
      await setStoredAuth(idToken, expiresAt);
      setState((s) => ({
        ...s,
        token: idToken,
        user: user as User,
        isAuthenticated: true,
      }));
      startRefreshTimer(expiresAt);
      return {};
    } catch (e) {
      if (!mounted.current) return {};
      const msg = e instanceof Error ? e.message : 'Erreur de connexion';
      const friendly = msg.includes('auth/invalid-credential') || msg.includes('auth/user-not-found')
        ? 'Email ou mot de passe incorrect.'
        : msg;
      return { error: friendly };
    }
  }, [startRefreshTimer]);

  const loginWithGoogle = useCallback(async () => {
    try {
      const res = await signInWithGoogle();
      if (!mounted.current) return {};
      if (!res.ok) return { error: res.error };
      const { data, error } = await authApi.verifyToken(res.idToken);
      if (!mounted.current) return {};
      if (error || !data?.user) return { error: error || 'Erreur vérification token' };
      const expiresAt = new Date(Date.now() + 55 * 60 * 1000).toISOString();
      await setStoredAuth(res.idToken, expiresAt);
      setState((s) => ({
        ...s,
        token: res.idToken,
        user: data.user as User,
        isAuthenticated: true,
      }));
      startRefreshTimer(expiresAt);
      return {};
    } catch (e) {
      if (!mounted.current) return {};
      const msg = e instanceof Error ? e.message : 'Erreur connexion Google';
      return { error: msg };
    }
  }, [startRefreshTimer]);

  const register = useCallback(
    async (body: { email: string; password: string; password_confirm: string; first_name?: string; last_name?: string }) => {
      if (body.password !== body.password_confirm) return { error: 'Les mots de passe ne correspondent pas.' };
      if (body.password.length < 6) return { error: 'Le mot de passe doit contenir au moins 6 caractères.' };
      try {
        const res = await firebaseRegisterThenVerify(
          body.email.trim().toLowerCase(),
          body.password,
          body.first_name,
          body.last_name
        );
        if (!mounted.current) return {};
        if ('error' in res) return { error: res.error };
        const { token: idToken, user } = res;
        const expiresAt = new Date(Date.now() + 55 * 60 * 1000).toISOString();
        await setStoredAuth(idToken, expiresAt);
        setState((s) => ({
          ...s,
          token: idToken,
          user: user as User,
          isAuthenticated: true,
        }));
        startRefreshTimer(expiresAt);
        return {};
      } catch (e) {
        if (!mounted.current) return {};
        const msg = e instanceof Error ? e.message : 'Erreur lors de l\'inscription';
        const friendly = msg.includes('auth/email-already-in-use')
          ? 'Cet email est déjà utilisé.'
          : msg;
        return { error: friendly };
      }
    },
    [startRefreshTimer]
  );

  const logout = useCallback(async () => {
    if (state.token) await authApi.logout(state.token).catch(() => {});
    stopRefreshTimer();
    await clearStoredAuth();
    if (mounted.current) setState((s) => ({ ...s, token: null, user: null, isAuthenticated: false }));
  }, [state.token]);

  const refreshUser = useCallback(async () => {
    const t = await getStoredToken();
    if (!t) return;
    const { data } = await authApi.getProfile(t);
    if (mounted.current && data?.user) setState((s) => ({ ...s, user: data.user }));
  }, []);

  const value: AuthContextValue = {
    ...state,
    login,
    loginWithGoogle,
    register,
    logout,
    refreshUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
