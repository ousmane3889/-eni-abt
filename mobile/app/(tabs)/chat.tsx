import { useState, useRef, useEffect, useCallback } from 'react';
import {
  View,
  Text,
  TextInput,
  Pressable,
  StyleSheet,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  Modal,
  ScrollView,
  Keyboard,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { router } from 'expo-router';
import { useTheme } from '../../src/theme/ThemeContext';
import { useAuth } from '../../src/auth/useAuth';
import { sendChat } from '../../src/api/chat';
import type { ChatMessage } from '../../src/types';

const SYSTEM_PROMPT = `Tu es l'assistant de la formation continue de l'ENI-ABT (École Nationale d'Ingénieurs Abderhamane Baba Touré). Tu réponds de manière utile et précise sur les formations et l'établissement.`;

const STORAGE_KEY = 'eni_chat_conversations';
const STORAGE_ACTIVE = 'eni_chat_active';

export interface Conversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  updatedAt: number;
}

function newConversation(): Conversation {
  return {
    id: 'c-' + Date.now(),
    title: 'Nouvelle conversation',
    messages: [],
    updatedAt: Date.now(),
  };
}

export default function ChatScreen() {
  const { colors } = useTheme();
  const { isAuthenticated, token } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [historyVisible, setHistoryVisible] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const flatListRef = useRef<FlatList>(null);

  const activeConversation = conversations.find((c) => c.id === activeId);
  const messages = activeConversation?.messages ?? [];

  const saveConversations = useCallback(async (convos: Conversation[], active: string | null) => {
    setConversations(convos);
    setActiveId(active);
    try {
      await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(convos));
      if (active) await AsyncStorage.setItem(STORAGE_ACTIVE, active);
    } catch (_) {}
  }, []);

  useEffect(() => {
    if (!isAuthenticated) router.replace('/login');
  }, [isAuthenticated]);

  useEffect(() => {
    (async () => {
      if (!loaded) {
        try {
          const raw = await AsyncStorage.getItem(STORAGE_KEY);
          const active = await AsyncStorage.getItem(STORAGE_ACTIVE);
          let convos: Conversation[] = raw ? JSON.parse(raw) : [];
          if (!Array.isArray(convos) || convos.length === 0) convos = [newConversation()];
          const aid = active && convos.some((c) => c.id === active) ? active : convos[0].id;
          setConversations(convos);
          setActiveId(aid);
        } catch (_) {
          const conv = newConversation();
          setConversations([conv]);
          setActiveId(conv.id);
        }
        setLoaded(true);
      }
    })();
  }, [loaded]);

  useEffect(() => {
    if (messages.length) flatListRef.current?.scrollToEnd({ animated: true });
  }, [messages.length]);

  async function send() {
    const text = input.trim();
    if (!text || loading || !activeId) return;
    if (!token) {
      router.replace('/login');
      return;
    }
    setInput('');
    setError('');
    Keyboard.dismiss();

    const userMsg: ChatMessage = { role: 'user', content: text };
    const prevMessages = messages;
    const newMessages = [...prevMessages, userMsg];

    setConversations((prev) => {
      const next = prev.map((c) =>
        c.id === activeId
          ? {
              ...c,
              title: c.title === 'Nouvelle conversation' ? text.slice(0, 40) + (text.length > 40 ? '…' : '') : c.title,
              messages: newMessages,
              updatedAt: Date.now(),
            }
          : c
      );
      (async () => {
        await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next));
        await AsyncStorage.setItem(STORAGE_ACTIVE, activeId);
      })();
      return next;
    });

    setLoading(true);
    const built: ChatMessage[] = [
      { role: 'system', content: SYSTEM_PROMPT },
      ...prevMessages,
      userMsg,
    ];
    const { data, error: err } = await sendChat(token, built);
    setLoading(false);
    if (err) {
      setError(err);
      return;
    }
    if (data?.reply) {
      const assistantMsg: ChatMessage = { role: 'assistant', content: data.reply };
      setConversations((prev) => {
        const next = prev.map((c) =>
          c.id === activeId ? { ...c, messages: [...newMessages, assistantMsg], updatedAt: Date.now() } : c
        );
        (async () => {
          await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next));
        })();
        return next;
      });
    }
  }

  function startNewConversation() {
    const conv = newConversation();
    setConversations((prev) => {
      const next = [conv, ...prev];
      (async () => {
        await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next));
        await AsyncStorage.setItem(STORAGE_ACTIVE, conv.id);
      })();
      return next;
    });
    setActiveId(conv.id);
    setHistoryVisible(false);
  }

  function selectConversation(id: string) {
    setActiveId(id);
    setHistoryVisible(false);
    (async () => {
      await AsyncStorage.setItem(STORAGE_ACTIVE, id);
    })();
  }

  if (!isAuthenticated) {
    return (
      <View style={[styles.centered, { backgroundColor: colors.bg }]}>
        <ActivityIndicator size="large" color={colors.primary} />
      </View>
    );
  }

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: colors.bg }]}
      behavior={Platform.OS === 'ios' ? 'padding' : 'padding'}
      keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
    >
      <View style={[styles.header, { backgroundColor: colors.surface3, borderColor: colors.border }]}>
        <Text style={[styles.headerTitle, { color: colors.text }]}>Assistant</Text>
        <Pressable
          style={[styles.historyBtn, { backgroundColor: colors.surface2, borderColor: colors.border }]}
          onPress={() => setHistoryVisible(true)}
        >
          <Text style={[styles.historyBtnText, { color: colors.primary }]}>Historique</Text>
        </Pressable>
      </View>

      {error ? (
        <View style={[styles.errorBar, { backgroundColor: 'rgba(239,68,68,0.2)', borderColor: colors.danger }]}>
          <Text style={[styles.errorText, { color: colors.danger }]}>{error}</Text>
        </View>
      ) : null}

      <FlatList
        ref={flatListRef}
        data={messages.filter((m) => m.role !== 'system')}
        keyExtractor={(_, i) => String(i)}
        contentContainerStyle={styles.listContent}
        keyboardShouldPersistTaps="handled"
        renderItem={({ item }) => (
          <View
            style={[
              styles.bubble,
              item.role === 'user'
                ? [styles.userBubble, { backgroundColor: colors.primary }]
                : [styles.assistantBubble, { backgroundColor: colors.surface2, borderColor: colors.border }],
            ]}
          >
            <Text style={[styles.bubbleText, item.role === 'user' ? styles.userBubbleText : { color: colors.text }]}>
              {item.content}
            </Text>
          </View>
        )}
        ListEmptyComponent={
          <View style={styles.empty}>
            <Text style={[styles.emptyText, { color: colors.muted }]}>
              Posez une question sur les formations ENI-ABT.
            </Text>
          </View>
        }
      />

      <View style={[styles.footer, { backgroundColor: colors.surface3, borderTopColor: colors.border }]}>
        <TextInput
          style={[styles.input, { backgroundColor: colors.surface2, borderColor: colors.border, color: colors.text }]}
          placeholder="Votre message..."
          placeholderTextColor={colors.muted}
          value={input}
          onChangeText={setInput}
          multiline
          numberOfLines={2}
          maxLength={4000}
          editable={!loading}
          blurOnSubmit={false}
        />
        <Pressable
          style={[styles.sendBtn, { backgroundColor: colors.primary }]}
          onPress={send}
          disabled={loading || !input.trim()}
        >
          {loading ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <Text style={styles.sendBtnText}>Envoyer</Text>
          )}
        </Pressable>
      </View>

      <Modal visible={historyVisible} transparent animationType="slide">
        <Pressable style={styles.modalOverlay} onPress={() => setHistoryVisible(false)}>
          <Pressable style={[styles.modalContent, { backgroundColor: colors.surface2 }]} onPress={(e) => e.stopPropagation()}>
            <View style={[styles.modalHeader, { borderColor: colors.border }]}>
              <Text style={[styles.modalTitle, { color: colors.text }]}>Historique du chat</Text>
              <Pressable onPress={() => setHistoryVisible(false)}>
                <Text style={{ color: colors.primary, fontSize: 16 }}>Fermer</Text>
              </Pressable>
            </View>
            <Pressable
              style={[styles.newConvoBtn, { backgroundColor: colors.primary }]}
              onPress={startNewConversation}
            >
              <Text style={styles.newConvoBtnText}>+ Nouvelle conversation</Text>
            </Pressable>
            <ScrollView style={styles.convoList}>
              {conversations.map((c) => (
                <Pressable
                  key={c.id}
                  style={[
                    styles.convoItem,
                    { backgroundColor: c.id === activeId ? colors.surface3 : 'transparent', borderColor: colors.border },
                  ]}
                  onPress={() => selectConversation(c.id)}
                >
                  <Text style={[styles.convoTitle, { color: colors.text }]} numberOfLines={1}>
                    {c.title}
                  </Text>
                  <Text style={[styles.convoMeta, { color: colors.muted }]}>
                    {c.messages.length} message{c.messages.length !== 1 ? 's' : ''}
                  </Text>
                </Pressable>
              ))}
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  centered: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  headerTitle: { fontSize: 18, fontWeight: '700' },
  historyBtn: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: 8, borderWidth: 1 },
  historyBtnText: { fontSize: 14, fontWeight: '600' },
  errorBar: { padding: 10, borderBottomWidth: 1 },
  errorText: { fontSize: 13 },
  listContent: { padding: 16, paddingBottom: 24, flexGrow: 1 },
  bubble: {
    maxWidth: '85%',
    padding: 14,
    borderRadius: 16,
    marginBottom: 10,
  },
  userBubble: { alignSelf: 'flex-end' },
  assistantBubble: { alignSelf: 'flex-start', borderWidth: 1 },
  bubbleText: { fontSize: 15, lineHeight: 22 },
  userBubbleText: { color: '#fff' },
  empty: { paddingVertical: 48, alignItems: 'center' },
  emptyText: { fontSize: 15 },
  footer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    padding: 10,
    paddingBottom: Platform.OS === 'ios' ? 24 : 10,
    borderTopWidth: 1,
    gap: 8,
    minHeight: 56,
  },
  input: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 22,
    paddingHorizontal: 14,
    paddingVertical: 10,
    fontSize: 16,
    maxHeight: 80,
  },
  sendBtn: {
    paddingHorizontal: 18,
    paddingVertical: 12,
    borderRadius: 22,
    justifyContent: 'center',
    alignItems: 'center',
    minHeight: 44,
    minWidth: 88,
  },
  sendBtnText: { color: '#fff', fontWeight: '600', fontSize: 15 },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.5)',
    justifyContent: 'flex-end',
  },
  modalContent: {
    borderTopLeftRadius: 16,
    borderTopRightRadius: 16,
    maxHeight: '70%',
    paddingBottom: 24,
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 16,
    borderBottomWidth: 1,
  },
  modalTitle: { fontSize: 18, fontWeight: '700' },
  newConvoBtn: {
    margin: 16,
    marginBottom: 8,
    paddingVertical: 14,
    borderRadius: 12,
    alignItems: 'center',
  },
  newConvoBtnText: { color: '#fff', fontWeight: '600', fontSize: 15 },
  convoList: { maxHeight: 320 },
  convoItem: {
    padding: 14,
    marginHorizontal: 16,
    marginBottom: 6,
    borderRadius: 10,
    borderWidth: 1,
  },
  convoTitle: { fontSize: 15, fontWeight: '500', marginBottom: 2 },
  convoMeta: { fontSize: 12 },
});
