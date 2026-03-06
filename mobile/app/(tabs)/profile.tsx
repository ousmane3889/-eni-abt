import { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  Pressable,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
  Alert,
} from 'react-native';
import { router } from 'expo-router';
import { useTheme } from '../../src/theme/ThemeContext';
import { useAuth } from '../../src/auth/useAuth';
import { changePassword } from '../../src/api/auth';

export default function ProfileScreen() {
  const { colors, mode, setMode } = useTheme();
  const { user, isAuthenticated, logout, token } = useAuth();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newPasswordConfirm, setNewPasswordConfirm] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  async function handleLogout() {
    Alert.alert('Déconnexion', 'Voulez-vous vous déconnecter ?', [
      { text: 'Annuler', style: 'cancel' },
      { text: 'Déconnexion', onPress: async () => await logout() },
    ]);
  }

  async function handleChangePassword() {
    if (!user || !token || !currentPassword || !newPassword || !newPasswordConfirm) {
      setError('Tous les champs sont requis.');
      return;
    }
    if (newPassword !== newPasswordConfirm) {
      setError('Les nouveaux mots de passe ne correspondent pas.');
      return;
    }
    if (newPassword.length < 8) {
      setError('Le nouveau mot de passe doit contenir au moins 8 caractères.');
      return;
    }
    setError('');
    setMessage('');
    setLoading(true);
    const { error: err } = await changePassword(token, currentPassword, newPassword, newPasswordConfirm);
    setLoading(false);
    if (err) {
      setError(err);
      return;
    }
    setMessage('Mot de passe modifié.');
    setCurrentPassword('');
    setNewPassword('');
    setNewPasswordConfirm('');
  }

  if (!isAuthenticated) {
    return (
      <ScrollView style={[styles.container, { backgroundColor: colors.bg }]} contentContainerStyle={styles.guest}>
        <Text style={[styles.guestTitle, { color: colors.text }]}>Profil</Text>
        <Text style={[styles.guestText, { color: colors.muted }]}>Connectez-vous pour accéder à votre profil.</Text>
        <Pressable style={[styles.btn, { backgroundColor: colors.primary }]} onPress={() => router.push('/login')}>
          <Text style={styles.btnText}>Connexion</Text>
        </Pressable>
        <Pressable style={[styles.btnOutline, { borderColor: colors.border }]} onPress={() => router.push('/register')}>
          <Text style={[styles.btnOutlineText, { color: colors.primary }]}>Inscription</Text>
        </Pressable>
      </ScrollView>
    );
  }

  return (
    <ScrollView style={[styles.container, { backgroundColor: colors.bg }]} contentContainerStyle={styles.content}>
      <Text style={[styles.title, { color: colors.text }]}>Profil</Text>
      <View style={[styles.card, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
        <Text style={[styles.label, { color: colors.muted }]}>Nom d'utilisateur</Text>
        <Text style={[styles.value, { color: colors.text }]}>{user?.username ?? '—'}</Text>
        <Text style={[styles.label, { color: colors.muted }]}>Email</Text>
        <Text style={[styles.value, { color: colors.text }]}>{user?.email ?? '—'}</Text>
        {user?.first_name || user?.last_name ? (
          <>
            <Text style={[styles.label, { color: colors.muted }]}>Nom</Text>
            <Text style={[styles.value, { color: colors.text }]}>
              {[user?.first_name, user?.last_name].filter(Boolean).join(' ') || '—'}
            </Text>
          </>
        ) : null}
      </View>

      <Text style={[styles.sectionTitle, { color: colors.text }]}>Thème</Text>
      <View style={[styles.row, { borderColor: colors.border }]}>
        <Pressable
          style={[styles.themeBtn, mode === 'light' && { backgroundColor: colors.primary }]}
          onPress={() => setMode('light')}
        >
          <Text style={[styles.themeBtnText, { color: mode === 'light' ? '#fff' : colors.text }]}>Clair</Text>
        </Pressable>
        <Pressable
          style={[styles.themeBtn, mode === 'dark' && { backgroundColor: colors.primary }]}
          onPress={() => setMode('dark')}
        >
          <Text style={[styles.themeBtnText, { color: mode === 'dark' ? '#fff' : colors.text }]}>Sombre</Text>
        </Pressable>
        <Pressable
          style={[styles.themeBtn, mode === 'system' && { backgroundColor: colors.primary }]}
          onPress={() => setMode('system')}
        >
          <Text style={[styles.themeBtnText, { color: mode === 'system' ? '#fff' : colors.text }]}>Système</Text>
        </Pressable>
      </View>

      <Text style={[styles.sectionTitle, { color: colors.text }]}>Changer le mot de passe</Text>
      {error ? <Text style={[styles.error, { color: colors.danger }]}>{error}</Text> : null}
      {message ? <Text style={[styles.message, { color: colors.success }]}>{message}</Text> : null}
      <TextInput
        style={[styles.input, { backgroundColor: colors.surface2, borderColor: colors.border, color: colors.text }]}
        placeholder="Mot de passe actuel"
        placeholderTextColor={colors.muted}
        value={currentPassword}
        onChangeText={setCurrentPassword}
        secureTextEntry
      />
      <TextInput
        style={[styles.input, { backgroundColor: colors.surface2, borderColor: colors.border, color: colors.text }]}
        placeholder="Nouveau mot de passe"
        placeholderTextColor={colors.muted}
        value={newPassword}
        onChangeText={setNewPassword}
        secureTextEntry
      />
      <TextInput
        style={[styles.input, { backgroundColor: colors.surface2, borderColor: colors.border, color: colors.text }]}
        placeholder="Confirmer le nouveau mot de passe"
        placeholderTextColor={colors.muted}
        value={newPasswordConfirm}
        onChangeText={setNewPasswordConfirm}
        secureTextEntry
      />
      <Pressable
        style={[styles.btn, { backgroundColor: colors.primary }]}
        onPress={handleChangePassword}
        disabled={loading}
      >
        {loading ? <ActivityIndicator color="#fff" /> : <Text style={styles.btnText}>Changer le mot de passe</Text>}
      </Pressable>

      <Pressable style={[styles.logoutBtn, { borderColor: colors.danger }]} onPress={handleLogout}>
        <Text style={[styles.logoutBtnText, { color: colors.danger }]}>Déconnexion</Text>
      </Pressable>
      <View style={{ height: 48 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 24, paddingBottom: 48 },
  guest: { flex: 1, padding: 24, justifyContent: 'center', alignItems: 'center' },
  guestTitle: { fontSize: 22, fontWeight: '700', marginBottom: 8 },
  guestText: { fontSize: 15, marginBottom: 24 },
  btn: { padding: 14, borderRadius: 8, width: '100%', alignItems: 'center', marginBottom: 12 },
  btnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  btnOutline: { padding: 14, borderRadius: 8, width: '100%', alignItems: 'center', borderWidth: 1 },
  btnOutlineText: { fontSize: 16, fontWeight: '600' },
  title: { fontSize: 24, fontWeight: '700', marginBottom: 20 },
  card: { padding: 20, borderRadius: 12, borderWidth: 1, marginBottom: 24 },
  label: { fontSize: 12, marginBottom: 4 },
  value: { fontSize: 16, marginBottom: 16 },
  sectionTitle: { fontSize: 18, fontWeight: '600', marginBottom: 12 },
  row: { flexDirection: 'row', gap: 8, marginBottom: 24, borderBottomWidth: 0 },
  themeBtn: { flex: 1, padding: 12, borderRadius: 8, alignItems: 'center' },
  themeBtnText: { fontSize: 14, fontWeight: '500' },
  input: { borderWidth: 1, borderRadius: 8, padding: 14, fontSize: 16, marginBottom: 12 },
  error: { fontSize: 14, marginBottom: 8 },
  message: { fontSize: 14, marginBottom: 8 },
  logoutBtn: { marginTop: 24, padding: 14, borderRadius: 8, alignItems: 'center', borderWidth: 1 },
  logoutBtnText: { fontSize: 16, fontWeight: '600' },
});
