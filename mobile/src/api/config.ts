/**
 * URL de base du backend. Utilise la config centralisée (extra + process.env).
 */
import { config } from '../config';

export const API_BASE_URL = config.apiUrl;

export const AUTH_TOKEN_KEY = 'eni_auth_token';
export const AUTH_EXPIRES_KEY = 'eni_auth_expires';
export const REFRESH_BEFORE_MS = 60 * 1000; // 1 min avant expiration
