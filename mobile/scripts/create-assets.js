#!/usr/bin/env node
// Crée des icônes PNG minimales (1x1 pixel) pour que Expo démarre sans erreur.
const fs = require('fs');
const path = require('path');

const dir = path.join(__dirname, '..', 'assets');
if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });

// Minimal PNG 1x1 transparent (valide)
const minimalPng = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64'
);

const files = ['icon.png', 'adaptive-icon.png', 'splash-icon.png'];
for (const f of files) {
  const p = path.join(dir, f);
  fs.writeFileSync(p, minimalPng);
  console.log('Created', p);
}
