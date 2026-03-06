/**
 * Connexion Google via expo-auth-session (compatible Expo Go).
 * Récupère l'id_token Google puis Firebase signInWithCredential.
 * Avec redirect custom (backend), le token arrive via deep link eniabt://redirect#id_token=...
 */
import * as AuthSession from 'expo-auth-session';
import * as WebBrowser from 'expo-web-browser';
import * as Linking from 'expo-linking';
import { config } from '../config';
import { getFirebaseAuth } from './firebase';

WebBrowser.maybeCompleteAuthSession();

const GOOGLE_DISCOVERY = {
  authorizationEndpoint: 'https://accounts.google.com/o/oauth2/v2/auth',
  revocationEndpoint: 'https://oauth2.googleapis.com/revoke',
};

/** Génère un nonce pour OpenID Connect (requis par Google pour response_type=id_token). */
function generateNonce(): string {
  const array = new Uint8Array(16);
  if (typeof globalThis.crypto !== 'undefined' && globalThis.crypto.getRandomValues) {
    globalThis.crypto.getRandomValues(array);
  } else {
    for (let i = 0; i < 16; i++) array[i] = Math.floor(Math.random() * 256);
  }
  return Array.from(array)
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

export type GoogleSignInResult =
  | { ok: true; idToken: string }
  | { ok: false; error: string };

function parseIdTokenFromDeepLinkUrl(url: string): string | null {
  if (!url || !url.includes('eniabt://redirect')) return null;
  const hashIndex = url.indexOf('#');
  if (hashIndex === -1) return null;
  const fragment = url.slice(hashIndex + 1);
  const params = new URLSearchParams(fragment);
  return params.get('id_token');
}

export async function signInWithGoogle(): Promise<GoogleSignInResult> {
  const auth = getFirebaseAuth();
  if (!auth) {
    return { ok: false, error: 'Firebase non configuré. Vérifiez EXPO_PUBLIC_FIREBASE_* dans .env' };
  }

  const googleWebClientId = config.googleWebClientId;
  if (!googleWebClientId) {
    return {
      ok: false,
      error: 'Google non configuré. Ajoutez EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID dans mobile/.env (Firebase → Auth → Google → Web client ID), puis redémarrez Expo (npm start -c).',
    };
  }

  const customRedirect = config.googleRedirectUri;
  const redirectUri = customRedirect
    ? customRedirect
    : AuthSession.makeRedirectUri({ useProxy: true, path: 'redirect' });
  if (__DEV__) {
    console.log('[Google Sign-In] Redirect URI:', redirectUri);
  }

  // Google exige un paramètre "nonce" pour response_type=id_token (OpenID Connect).
  const request = new AuthSession.AuthRequest({
    clientId: googleWebClientId.trim(),
    scopes: ['openid', 'email', 'profile'],
    redirectUri,
    responseType: 'id_token' as AuthSession.ResponseType,
    usePKCE: false,
    extraParams: { nonce: generateNonce() },
  });

  const useCustomRedirect = !!customRedirect;

  const tryFinishWithToken = async (idToken: string): Promise<GoogleSignInResult> => {
    try {
      const { GoogleAuthProvider, signInWithCredential } = await import('firebase/auth');
      const credential = GoogleAuthProvider.credential(idToken);
      const userCred = await signInWithCredential(auth, credential);
      const firebaseIdToken = await userCred.user.getIdToken();
      return { ok: true, idToken: firebaseIdToken };
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      return { ok: false, error: msg || 'Erreur connexion Google.' };
    }
  };

  try {
    if (useCustomRedirect) {
      return await new Promise<GoogleSignInResult>((resolve) => {
        let settled = false;
        let dismissTimerId: ReturnType<typeof setTimeout> | null = null;
        const doResolve = (r: GoogleSignInResult) => {
          if (settled) return;
          settled = true;
          if (dismissTimerId != null) clearTimeout(dismissTimerId);
          clearTimeout(timeoutId);
          subscription.remove();
          resolve(r);
        };

        const timeoutId = setTimeout(() => {
          doResolve({ ok: false, error: 'Délai dépassé. Réessayez.' });
        }, 120000);

        const subscription = Linking.addEventListener('url', (event) => {
          const token = parseIdTokenFromDeepLinkUrl(event.url);
          if (token) tryFinishWithToken(token).then(doResolve);
        });

        request.promptAsync(GOOGLE_DISCOVERY).then((result) => {
          if (result.type === 'success') {
            const params = result.params as { id_token?: string };
            const token = params?.id_token;
            if (token) {
              tryFinishWithToken(token).then(doResolve);
              return;
            }
          }
          if (result.type === 'cancel' || result.type === 'dismiss') {
            // Avec redirect custom, la page backend redirige vers eniabt:// ; le navigateur se ferme
            // et renvoie "dismiss" avant que le deep link soit reçu. On attend 4 s pour laisser
            // le temps au deep link d'arriver avant d'afficher "Connexion annulée".
            dismissTimerId = setTimeout(() => {
              dismissTimerId = null;
              doResolve({ ok: false, error: 'Connexion annulée.' });
            }, 4000);
          }
        });
      });
    }

    const result = await request.promptAsync(GOOGLE_DISCOVERY);
    if (result.type !== 'success') {
      if (result.type === 'cancel' || result.type === 'dismiss') {
        return { ok: false, error: 'Connexion annulée.' };
      }
      return { ok: false, error: 'Échec de la connexion Google.' };
    }

    const params = result.params as { id_token?: string };
    const idToken = params?.id_token;
    if (!idToken) {
      return { ok: false, error: 'Token Google non reçu.' };
    }

    return tryFinishWithToken(idToken);
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e);
    return { ok: false, error: msg || 'Erreur connexion Google.' };
  }
}
