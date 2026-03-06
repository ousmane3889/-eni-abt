export interface User {
  id: number;
  username: string;
  email: string;
  first_name?: string;
  last_name?: string;
  student_number?: string;
  programme?: string;
  role?: string | { name: string };
}

export interface AuthResponse {
  token: string;
  expires_at: string;
  user: User;
}

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

export interface Conversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  updatedAt: number;
}

export interface FormationItem {
  id: string;
  title: string;
  shortDesc: string;
  description: string;
  image: string;
}
