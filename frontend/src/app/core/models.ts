export interface Health {
  status: string;
  ai_provider: string;
  embedding_provider: string;
}

export interface Task {
  id: number;
  day: number;
  title: string;
  minutes: number;
  done: boolean;
}

export interface Plan {
  id: number;
  title: string;
  goal: string;
  created_at: string;
  tasks: Task[];
}

export interface PlanRequest {
  goal: string;
  days: number;
  minutes_per_day: number;
}

export interface Proposal {
  id: number;
  plan_id: number;
  day: number;
  title: string;
  minutes: number;
  reason: string;
  status: 'pending' | 'approved' | 'rejected';
}

export interface Note {
  id: number;
  name: string;
  created_at: string;
  chunk_count: number;
}

export interface Source {
  number: number;
  note_name: string;
  text: string;
  similarity: number;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export type ChatEvent =
  { event: 'delta'; data: { text: string } } | { event: 'done'; data: object };

export type AskEvent =
  | { event: 'delta'; data: { text: string } }
  | { event: 'done'; data: { answer: string; sources: Source[]; cited: boolean } };

export type AgentEvent =
  | { event: 'step'; data: { step: number; tool: string; ok: boolean } }
  | { event: 'proposal'; data: Proposal }
  | { event: 'done'; data: { text: string; stopped: boolean } };
