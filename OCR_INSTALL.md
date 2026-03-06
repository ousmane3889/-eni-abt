# Installation OCR pour les PDF scannés

Pour extraire le texte des **PDF scannés** (images), l'application utilise Tesseract et Poppler.

## Windows (méthode rapide avec winget)

```powershell
# 1. Packages Python
pip install pytesseract pdf2image Pillow

# 2. Tesseract-OCR
winget install UB-Mannheim.TesseractOCR --accept-package-agreements

# 3. Poppler
winget install oschwartz10612.Poppler --accept-package-agreements
```

**Redémarrer le terminal** après l'installation pour que Poppler soit dans le PATH.

### Configuration (.env)
```
TESSERACT_LANG=fra+eng
# TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe  (si non trouvé)
# POPPLER_PATH=C:\chemin\poppler\bin  (si Poppler pas dans PATH)
```

## Installation manuelle

- Tesseract : https://github.com/UB-Mannheim/tesseract/wiki (cocher "French")
- Poppler : https://github.com/oschwartz10612/poppler-windows/releases
