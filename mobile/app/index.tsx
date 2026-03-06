import { Redirect } from 'expo-router';
import { useAuth } from '../src/auth/useAuth';
import { View, ActivityIndicator, StyleSheet } from 'react-native';

export default function Index() {
  const { isLoading, isAuthenticated } = useAuth();

  if (isLoading) {
    return (
      <View style={[styles.centered, { backgroundColor: '#161a22' }]}>
        <ActivityIndicator size="large" color="#2e5ee5" />
      </View>
    );
  }

  return <Redirect href="/(tabs)/accueil" />;
}

const styles = StyleSheet.create({
  centered: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
});
