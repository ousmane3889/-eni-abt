# Tester l'app mobile avec l'émulateur Android

## 1. Configurer ANDROID_HOME (obligatoire pour l’extension)

Si l’extension affiche **« pas configuré »** ou **« ANDROID_HOME not set »**, il faut définir la variable d’environnement **ANDROID_HOME** sous Windows :

### Étapes sur Windows

1. **Ouvrir les variables d’environnement**  
   - Touche **Windows** → taper **« variables d’environnement »**  
   - Cliquer sur **« Modifier les variables d’environnement système »**

2. **Ajouter ANDROID_HOME**  
   - Cliquer sur **« Variables d’environnement »**  
   - Sous **« Variables utilisateur »** (ou **« Variables système »**), cliquer **« Nouvelle »**  
   - **Nom :** `ANDROID_HOME`  
   - **Valeur :** `C:\Users\USER\AppData\Local\Android\Sdk`  
     (remplacez `USER` par votre nom d’utilisateur Windows si besoin ; ou si le SDK est ailleurs, mettez le chemin de votre dossier **Sdk** Android)

3. **Optionnel – PATH**  
   Pour que les outils en ligne de commande marchent partout, ajoutez au **PATH** :  
   - `%ANDROID_HOME%\platform-tools`  
   - `%ANDROID_HOME%\emulator`

4. **Redémarrer Cursor** (fermer complètement puis rouvrir le projet).  
   L’extension Android Launcher lit les variables au démarrage.

Le fichier **`.vscode/settings.json`** du projet définit aussi `ANDROID_HOME` pour le terminal intégré. Si votre SDK n’est pas dans `C:\Users\USER\AppData\Local\Android\Sdk`, adaptez le chemin dans ce fichier.

## 2. Extension Cursor / VS Code (recommandée)

Extension recommandée : **Android Launcher** (Dannark).

- À l’ouverture du projet, Cursor peut proposer d’installer les extensions recommandées → accepter.
- Ou : **Ctrl+Shift+X** (Extensions), chercher **"Android Launcher"** par Dannark, puis **Installer**.

**Utilisation :**

1. **Ctrl+Shift+P** → taper **"Run Android Emulator"**.
2. Choisir un appareil virtuel dans la liste (il faut en avoir créé au moins un dans Android Studio).
3. Une fois l’émulateur démarré : dans un terminal, `cd mobile` puis `npx expo start --android`.  
   L’app s’ouvrira dans l’émulateur.

## 3. Prérequis : Android Studio et SDK

1. Télécharger **Android Studio** : [developer.android.com/studio](https://developer.android.com/studio).
2. Lors de l’installation, cocher **Android SDK** et **Android Virtual Device (AVD)**.
3. Après installation : **More Actions** → **Virtual Device Manager** → **Create Device** → choisir un appareil (ex. Pixel 6) et une image système (ex. API 34), puis **Finish**.
4. Noter le chemin du SDK (souvent `C:\Users\<Vous>\AppData\Local\Android\Sdk`) et l’utiliser pour **ANDROID_HOME** comme au §1.

## 4. Lancer l’app Expo sur l’émulateur

Avec l’émulateur déjà ouvert :

```bash
cd mobile
npx expo start --android
```

Ou `npm run android` si le script est configuré. L’app se build et s’ouvre dans l’émulateur.

## 5. Dépannage

- **"ANDROID_HOME not set"** : définir `ANDROID_HOME` (et éventuellement ajouter `platform-tools` au `PATH`). Redémarrer Cursor après modification.
- **Aucun émulateur dans la liste** : créer un AVD dans Android Studio (Virtual Device Manager).
- **Virtualisation** : activer VT-x (Intel) ou AMD-V dans le BIOS si les émulateurs ne démarrent pas.
