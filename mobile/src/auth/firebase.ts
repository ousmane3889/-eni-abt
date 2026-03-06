import { initializeApp } from 'firebase/app';
import { getAuth, type Auth } from 'firebase/auth';
import { config } from '../config';

let auth: Auth | null = null;

function getFirebaseAuth(): Auth | null {
  if (auth) return auth;
  try {
    const apiKey = config.firebaseApiKey;
    const authDomain = config.firebaseAuthDomain;
    const projectId = config.firebaseProjectId;
    if (!apiKey || !authDomain || !projectId) return null;
    const app = initializeApp({ apiKey, authDomain, projectId });
    auth = getAuth(app);
    return auth;
  } catch {
    return null;
  }
}

export { getFirebaseAuth };
