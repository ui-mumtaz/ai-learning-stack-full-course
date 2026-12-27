import { Injectable } from '@angular/core';
import { send } from './backend';
import {
  AgentEvent,
  AskEvent,
  ChatEvent,
  ChatMessage,
  Health,
  Note,
  Plan,
  PlanRequest,
  Proposal,
  Task,
} from './models';
import { readSse } from './sse';

/** An error with a message that we can show to the user. */
export class ApiError extends Error {}

export function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Try again.';
}

@Injectable({ providedIn: 'root' })
export class Api {
  health = () => this.json<Health>('/api/health');

  plans = () => this.json<Plan[]>('/api/plans');
  generatePlan = (request: PlanRequest) => this.json<Plan>('/api/plans/generate', 'POST', request);
  deletePlan = (id: number) => this.json<void>(`/api/plans/${id}`, 'DELETE');
  markTask = (id: number, done: boolean) => this.json<Task>(`/api/tasks/${id}`, 'PATCH', { done });

  proposals = (planId: number) => this.json<Proposal[]>(`/api/plans/${planId}/proposals`);
  decide = (id: number, decision: 'approve' | 'reject') =>
    this.json<Proposal>(`/api/proposals/${id}/${decision}`, 'POST');

  notes = () => this.json<Note[]>('/api/notes');
  deleteNote = (id: number) => this.json<void>(`/api/notes/${id}`, 'DELETE');
  uploadNote(file: File): Promise<Note> {
    const form = new FormData();
    form.append('file', file);
    return this.json<Note>('/api/notes', 'POST', form);
  }

  chat = (messages: ChatMessage[], signal: AbortSignal) =>
    this.stream<ChatEvent>('/api/chat', { messages }, signal);
  askNotes = (question: string, signal: AbortSignal) =>
    this.stream<AskEvent>('/api/notes/ask', { question }, signal);
  runAgent = (planId: number, request: string, signal: AbortSignal) =>
    this.stream<AgentEvent>('/api/agent/run', { plan_id: planId, request }, signal);

  private async json<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
    const response = await this.request(path, method, body);
    return response.status === 204 ? (undefined as T) : response.json();
  }

  private async *stream<T>(path: string, body: unknown, signal: AbortSignal): AsyncGenerator<T> {
    const response = await this.request(path, 'POST', body, signal);
    let finished = false;
    for await (const event of readSse(response.body!)) {
      if (event.event === 'error') {
        throw new ApiError((event.data as { message: string }).message);
      }
      if (event.event === 'done') finished = true;
      yield event as T;
    }
    if (!finished) throw new ApiError('The connection closed before the answer was complete.');
  }

  private async request(path: string, method: string, body?: unknown, signal?: AbortSignal) {
    const isForm = body instanceof FormData;
    let response: Response;
    try {
      response = await send(path, {
        method,
        signal,
        // For a form, the browser must write this header itself.
        headers: body && !isForm ? { 'Content-Type': 'application/json' } : undefined,
        body: isForm ? body : body && JSON.stringify(body),
      } as RequestInit);
    } catch (error) {
      if (signal?.aborted) throw error;
      throw new ApiError('Could not reach the server. Is the API running?');
    }
    if (!response.ok) throw new ApiError(await this.problem(response));
    return response;
  }

  private async problem(response: Response): Promise<string> {
    const body = await response.json().catch(() => null);
    if (typeof body?.detail === 'string') return body.detail;
    if (response.status === 422) return 'Please check what you typed.';
    return 'The server could not answer. Is the API running?';
  }
}
