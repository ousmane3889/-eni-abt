import { ScrollView, Text, View, StyleSheet, Pressable } from 'react-native';
import { router } from 'expo-router';
import { useTheme } from '../../src/theme/ThemeContext';
import { FORMATIONS } from '../../src/data/formations';

export default function FormationsScreen() {
  const { colors } = useTheme();

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: colors.bg }]}
      contentContainerStyle={styles.content}
    >
      <Text style={[styles.title, { color: colors.text }]}>Nos formations</Text>
      {FORMATIONS.map((f) => (
        <Pressable
          key={f.id}
          style={[styles.card, { backgroundColor: colors.surface2, borderColor: colors.border }]}
          onPress={() => router.push({ pathname: '/formation/[id]', params: { id: f.id } })}
        >
          <Text style={[styles.cardTitle, { color: colors.text }]}>{f.title}</Text>
          <Text style={[styles.cardDesc, { color: colors.muted }]}>{f.shortDesc}</Text>
          <Text style={[styles.link, { color: colors.primary }]}>En savoir plus</Text>
        </Pressable>
      ))}
      <View style={{ height: 24 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 24, paddingBottom: 48 },
  title: { fontSize: 24, fontWeight: '700', marginBottom: 24 },
  card: {
    padding: 20,
    borderRadius: 12,
    borderWidth: 1,
    marginBottom: 16,
  },
  cardTitle: { fontSize: 18, fontWeight: '600', marginBottom: 6 },
  cardDesc: { fontSize: 14, marginBottom: 12 },
  link: { fontSize: 15, fontWeight: '500' },
});
