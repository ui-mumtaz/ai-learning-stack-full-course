import { Injectable, computed, inject, signal } from '@angular/core';
import { Api, errorText } from '../core/api';
import { ChatMessage } from '../core/models';

export interface ShownMessage extends ChatMessage {
  id: number;
  state: 'done' | 'streaming' | 'stopped' | 'failed';
  error?: string;
}

const HISTORY_LIMIT = 20;

@Injectable({ providedIn: 'root' })
export class ChatStore {
  private readonly api = inject(Api);
  private readonly list = signal<ShownMessage[]>([]);
  private abort: AbortController | null = null;
  private nextId = 1;

  readonly messages = this.list.asReadonly();
  readonly busy = computed(() => this.list().at(-1)?.state === 'streaming');
  readonly canRetry = computed(() => {
    const state = this.list().at(-1)?.state;
    return state === 'failed' || state === 'stopped';
  });

  async ask(text: string): Promise<void> {
    const content = text.trim();
    if (!content || this.busy()) return;
    this.list.update((list) => [...list, this.message('user', content, 'done')]);
    await this.answer();
  }

  async retry(): Promise<void> {
    if (!this.canRetry()) return;
    this.list.update((list) => list.slice(0, -1));
    await this.answer();
  }

  stop(): void {
    this.abort?.abort();
  }

  clear(): void {
    this.stop();
    this.list.set([]);
  }

  private async answer(): Promise<void> {
    const history = this.list()
      .filter((message) => message.content)
      .slice(-HISTORY_LIMIT)
      .map(({ role, content }) => ({ role, content }));
    const reply = this.message('assistant', '', 'streaming');
    this.list.update((list) => [...list, reply]);
    const abort = (this.abort = new AbortController());

    try {
      for await (const event of this.api.chat(history, abort.signal)) {
        if (event.event === 'delta') {
          this.change(reply.id, (m) => ({ ...m, content: m.content + event.data.text }));
        }
      }
      this.change(reply.id, (m) => ({ ...m, state: 'done' }));
    } catch (error) {
      if (abort.signal.aborted) this.change(reply.id, (m) => ({ ...m, state: 'stopped' }));
      else this.change(reply.id, (m) => ({ ...m, state: 'failed', error: errorText(error) }));
    }
  }

  private message(role: ChatMessage['role'], content: string, state: ShownMessage['state']) {
    return { id: this.nextId++, role, content, state };
  }

  private change(id: number, edit: (message: ShownMessage) => ShownMessage): void {
    this.list.update((list) => list.map((m) => (m.id === id ? edit(m) : m)));
  }
}
