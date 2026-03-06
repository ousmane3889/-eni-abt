import { ScrollView, Text, View, StyleSheet } from 'react-native';
import { useTheme } from '../../src/theme/ThemeContext';

export default function PresentationScreen() {
  const { colors } = useTheme();

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: colors.bg }]}
      contentContainerStyle={styles.content}
    >
      <Text style={[styles.h1, { color: colors.text }]}>Présentation de l'ENI-ABT</Text>
      <Text style={[styles.p, { color: colors.text }]}>
        L'École Nationale d'Ingénieurs Abderhamane Baba Touré (ENI-ABT) forme des cadres
        hautement qualifiés dans les domaines scientifiques et technologiques. Découvrez notre
        histoire, nos valeurs et notre mission.
      </Text>

      <Text style={[styles.h2, { color: colors.text }]}>Histoire</Text>
      <Text style={[styles.p, { color: colors.text }]}>
        Créée le 14 avril 1939, l'Ecole nationale d'Ingénieurs – Abderhamane Baba Touré (ENI-ABT)
        a subi plusieurs mutations, de l'Ecole des Travaux Publics formant des dessinateurs
        jusqu'à la formation des ingénieurs de conception dans plusieurs domaines. Elle commença
        comme l'Ecole des Travaux Publics (ETP) de l'A.O.P destinée à former des adjoints
        techniques. La première réforme érigea l'ETP en Ecole Nationale d'Ingénieurs (ENI) en
        1962. En septembre 1973 le recrutement fut conditionné au Baccalauréat et au Brevet
        de technicien 2, pour la formation des ingénieurs des sciences appliquées en industrie,
        génie civil, géologie et mine, topographie, géodésie, informatique et télécommunication.
        L'ENI a été rattachée à la Direction Nationale de l'Enseignement Supérieur et de la
        Recherche Scientifique (DNESRS). En juin 2006 l'ENI fut baptisée au nom de son premier
        Directeur Malien Abderhamane Baba Touré (ENI – ABT).
      </Text>

      <Text style={[styles.h2, { color: colors.text }]}>Valeurs</Text>
      <Text style={[styles.p, { color: colors.text }]}>
        Former des ingénieurs compétents capables de répondre aux besoins technologiques et
        industriels du pays.
      </Text>

      <Text style={[styles.h2, { color: colors.text }]}>Missions</Text>
      <View style={styles.ul}>
        <Text style={[styles.li, { color: colors.text }]}>• Excellence académique</Text>
        <Text style={[styles.li, { color: colors.text }]}>• Innovation</Text>
        <Text style={[styles.li, { color: colors.text }]}>• Discipline et rigueur</Text>
      </View>

      <View style={{ height: 32 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: 24, paddingBottom: 48 },
  h1: { fontSize: 24, fontWeight: '700', marginBottom: 16 },
  h2: { fontSize: 20, fontWeight: '600', marginTop: 24, marginBottom: 8 },
  p: { fontSize: 15, lineHeight: 24, marginBottom: 12 },
  ul: { marginLeft: 8 },
  li: { fontSize: 15, lineHeight: 28 },
});
