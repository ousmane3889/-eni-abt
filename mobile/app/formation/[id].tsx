import { useLocalSearchParams, useRouter } from 'expo-router';
import { ScrollView, Text, View, StyleSheet, Pressable } from 'react-native';
import { useTheme } from '../../src/theme/ThemeContext';
import { FORMATIONS } from '../../src/data/formations';

export default function FormationDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { colors } = useTheme();
  const formation = id ? FORMATIONS.find((f) => f.id === id) : null;

  if (!formation) {
    return (
      <View style={[styles.centered, { backgroundColor: colors.bg }]}>
        <Text style={{ color: colors.text }}>Formation introuvable</Text>
        <Pressable onPress={() => router.replace('/(tabs)/formations')} style={styles.backBtn}>
          <Text style={{ color: colors.primary }}>Retour</Text>
        </Pressable>
      </View>
    );
  }

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: colors.bg }]}
      contentContainerStyle={styles.content}
    >
      <Pressable onPress={() => router.replace('/(tabs)/formations')} style={styles.backBtn}>
        <Text style={{ color: colors.primary }}>← Retour</Text>
      </Pressable>
      <Text style={[styles.title, { color: colors.text }]}>{formation.title}</Text>
      <Text style={[styles.shortDesc, { color: colors.muted }]}>{formation.shortDesc}</Text>
      <Text style={[styles.description, { color: colors.text }]}>{formation.description}</Text>
      <View style={{ height: 32 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 24, paddingBottom: 48 },
  centered: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24 },
  backBtn: { marginBottom: 16 },
  title: { fontSize: 24, fontWeight: '700', marginBottom: 8 },
  shortDesc: { fontSize: 16, marginBottom: 16 },
  description: { fontSize: 15, lineHeight: 24 },
});
