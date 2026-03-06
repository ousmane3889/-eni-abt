import { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  Pressable,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  ScrollView,
  Alert,
} from 'react-native';
import { router } from 'expo-router';
import { useTheme } from '../src/theme/ThemeContext';
import { useAuth } from '../src/auth/useAuth';

export default function RegisterScreen() {
  const { colors } = useTheme();
  const { register, loginWithGoogle } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleSubmit() {
    const e = email.trim().toLowerCase();
    if (!e) {
      setError("L'email est requis.");
      return;
    }
    if (password !== passwordConfirm) {
      setError('Les mots de passe ne correspondent pas.');
      return;
    }
    if (password.length < 6) {
      setError('Le mot de passe doit contenir au moins 6 caractères (Firebase).');
      return;
    }
    setError('');
    setLoading(true);
    const { error: err } = await register({
      email: e,
      password,
      password_confirm: passwordConfirm,
      first_name: firstName.trim() || undefined,
      last_name: lastName.trim() || undefined,
    });
    setLoading(false);
    if (err) {
      setError(err);
      return;
    }
    router.replace('/(tabs)/accueil');
  }

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: colors.bg }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
        <View style={[styles.card, { backgroundColor: colors.surface2, borderColor: colors.border }]}>
          <Pressable onPress={() => router.replace('/login')} style={styles.back}>
            <Text style={{ color: colors.muted }}>← Retour</Text>
          </Pressable>
          <Text style={[styles.title, { color: colors.text }]}>Inscription</Text>
          {error ? (
            <View style={[styles.alert, { backgroundColor: 'rgba(239,68,68,0.2)', borderColor: colors.danger }]}>
              <Text style={[styles.alertText, { color: colors.danger }]}>{error}</Text>
            </View>
          ) : null}
          <TextInput
            style={[styles.input, { backgroundColor: colors.surface3, borderColor: colors.border, color: colors.text }]}
            placeholder="Email *"
            placeholderTextColor={colors.muted}
            value={email}
            onChangeText={setEmail}
            keyboardType="email-address"
            autoCapitalize="none"
          />
          <TextInput
            style={[styles.input, { backgroundColor: colors.surface3, borderColor: colors.border, color: colors.text }]}
            placeholder="Prénom"
            placeholderTextColor={colors.muted}
            value={firstName}
            onChangeText={setFirstName}
          />
          <TextInput
            style={[styles.input, { backgroundColor: colors.surface3, borderColor: colors.border, color: colors.text }]}
            placeholder="Nom"
            placeholderTextColor={colors.muted}
            value={lastName}
            onChangeText={setLastName}
          />
          <TextInput
            style={[styles.input, { backgroundColor: colors.surface3, borderColor: colors.border, color: colors.text }]}
            placeholder="Mot de passe *"
            placeholderTextColor={colors.muted}
            value={password}
            onChangeText={setPassword}
            secureTextEntry
          />
          <TextInput
            style={[styles.input, { backgroundColor: colors.surface3, borderColor: colors.border, color: colors.text }]}
            placeholder="Confirmer le mot de passe *"
            placeholderTextColor={colors.muted}
            value={passwordConfirm}
            onChangeText={setPasswordConfirm}
            secureTextEntry
          />
          <Pressable
            style={[styles.btn, { backgroundColor: colors.primary }]}
            onPress={handleSubmit}
            disabled={loading}
          >
            {loading ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <Text style={styles.btnText}>S'inscrire avec Email</Text>
            )}
          </Pressable>
          <Text style={[styles.divider, { color: colors.muted }]}>— ou —</Text>
          <Pressable
            style={[styles.btnGoogle, { borderColor: colors.border }]}
            onPress={async () => {
              setError('');
              setLoading(true);
              const { error: err } = await loginWithGoogle();
              setLoading(false);
              if (err) setError(err);
              else router.replace('/(tabs)/accueil');
            }}
            disabled={loading}
          >
            <Text style={[styles.btnTextGoogle, { color: colors.text }]}>S'inscrire avec Google</Text>
          </Pressable>
          <Pressable onPress={() => router.push('/login')} style={styles.linkWrap}>
            <Text style={[styles.link, { color: colors.primary }]}>Déjà un compte ? Se connecter</Text>
          </Pressable>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  scroll: { padding: 24, paddingVertical: 48 },
  card: { padding: 24, borderRadius: 12, borderWidth: 1 },
  back: { marginBottom: 16 },
  title: { fontSize: 22, fontWeight: '700', marginBottom: 20, textAlign: 'center' },
  alert: { padding: 12, borderRadius: 8, marginBottom: 16, borderWidth: 1 },
  alertText: { fontSize: 14 },
  input: {
    borderWidth: 1,
    borderRadius: 8,
    padding: 14,
    fontSize: 16,
    marginBottom: 12,
  },
  btn: { padding: 14, borderRadius: 8, marginTop: 8, alignItems: 'center' },
  btnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  divider: { textAlign: 'center' as const, marginVertical: 12, fontSize: 14 },
  btnGoogle: { padding: 14, borderRadius: 8, borderWidth: 1, alignItems: 'center' },
  btnTextGoogle: { fontSize: 16, fontWeight: '600' },
  linkWrap: { marginTop: 20, alignItems: 'center' },
  link: { fontSize: 15 },
});
