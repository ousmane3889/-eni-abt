import { ScrollView, Text, View, StyleSheet, Pressable } from 'react-native';
import { router } from 'expo-router';
import { useTheme } from '../../src/theme/ThemeContext';

export default function AccueilScreen() {
  const { colors } = useTheme();

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: colors.bg }]}
      contentContainerStyle={styles.content}
    >
      <View style={[styles.hero, { backgroundColor: colors.primary }]}>
        <Text style={styles.heroTitle}>ENI-ABT SmartGuide</Text>
        <Text style={styles.heroSubtitle}>
          Plateforme informative et assistant intelligent de la formation continue de
          l'École Nationale d'Ingénieurs Abderhamane Baba Touré (ENI-ABT).
        </Text>
        <Pressable
          style={({ pressed }) => [styles.heroBtn, pressed && styles.heroBtnPressed]}
          onPress={() => router.push('/(tabs)/presentation')}
        >
          <Text style={styles.heroBtnText}>Découvrir l'ENI-ABT</Text>
        </Pressable>
      </View>

      <View style={[styles.section, { backgroundColor: colors.surface2 }]}>
        <Text style={[styles.sectionTitle, { color: colors.text }]}>
          Pourquoi choisir la formation continue ENI-ABT ?
        </Text>
        <View style={[styles.box, { backgroundColor: colors.surface3, borderColor: colors.border }]}>
          <Text style={[styles.boxTitle, { color: colors.text }]}>Formation d'excellence</Text>
          <Text style={[styles.boxText, { color: colors.text }]}>
            Des programmes adaptés aux nouvelles technologies.
          </Text>
        </View>
        <View style={[styles.box, { backgroundColor: colors.surface3, borderColor: colors.border }]}>
          <Text style={[styles.boxTitle, { color: colors.text }]}>Innovation</Text>
          <Text style={[styles.boxText, { color: colors.text }]}>
            Un environnement moderne pour développer vos compétences.
          </Text>
        </View>
        <View style={[styles.box, { backgroundColor: colors.surface3, borderColor: colors.border }]}>
          <Text style={[styles.boxTitle, { color: colors.text }]}>Insertion professionnelle</Text>
          <Text style={[styles.boxText, { color: colors.text }]}>
            Des diplômés très recherchés par les entreprises.
          </Text>
        </View>
      </View>

      <View style={[styles.cta, { backgroundColor: colors.primary }]}>
        <Text style={styles.ctaTitle}>Prêt à rejoindre l'ENI-ABT ?</Text>
        <Pressable
          style={({ pressed }) => [styles.ctaBtn, pressed && styles.ctaBtnPressed]}
          onPress={() => router.push('/(tabs)/formations')}
        >
          <Text style={styles.ctaBtnText}>Voir les formations</Text>
        </Pressable>
      </View>

      <View style={[styles.footer, { backgroundColor: colors.surface3 }]}>
        <Text style={[styles.footerText, { color: colors.muted }]}>
          © 2026 ENI-ABT SmartGuide — Tous droits réservés
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { paddingBottom: 24 },
  hero: {
    padding: 32,
    paddingTop: 48,
    paddingBottom: 48,
  },
  heroTitle: {
    fontSize: 26,
    fontWeight: '700',
    color: '#fff',
    marginBottom: 12,
  },
  heroSubtitle: {
    fontSize: 16,
    color: '#fff',
    opacity: 0.95,
    marginBottom: 24,
    lineHeight: 24,
  },
  heroBtn: {
    backgroundColor: 'rgba(255,255,255,0.25)',
    paddingVertical: 14,
    paddingHorizontal: 24,
    borderRadius: 8,
    alignSelf: 'flex-start',
  },
  heroBtnPressed: { opacity: 0.9 },
  heroBtnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  section: {
    padding: 24,
    paddingTop: 32,
  },
  sectionTitle: {
    fontSize: 20,
    fontWeight: '700',
    marginBottom: 20,
    textAlign: 'center',
  },
  box: {
    padding: 20,
    borderRadius: 12,
    borderWidth: 1,
    marginBottom: 16,
  },
  boxTitle: { fontSize: 18, fontWeight: '600', marginBottom: 8 },
  boxText: { fontSize: 15, lineHeight: 22 },
  cta: {
    padding: 32,
    alignItems: 'center',
  },
  ctaTitle: { fontSize: 20, fontWeight: '700', color: '#fff', marginBottom: 16 },
  ctaBtn: {
    backgroundColor: 'rgba(255,255,255,0.2)',
    paddingVertical: 14,
    paddingHorizontal: 28,
    borderRadius: 8,
  },
  ctaBtnPressed: { opacity: 0.9 },
  ctaBtnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  footer: {
    padding: 24,
    alignItems: 'center',
  },
  footerText: { fontSize: 13 },
});
