import { Component, DestroyRef, inject, resource, signal } from '@angular/core';
import { Api, errorText } from '../core/api';
import { Source } from '../core/models';

interface Answer {
  text: string;
  sources: Source[];
  cited: boolean;
  done: boolean;
}

@Component({
  selector: 'app-notes',
  templateUrl: './notes.html',
})
export class Notes {
  private readonly api = inject(Api);
  private abort: AbortController | null = null;

  protected readonly notes = resource({ loader: () => this.api.notes() });
  protected readonly question = signal('');
  protected readonly answer = signal<Answer | null>(null);
  protected readonly busy = signal(false);
  protected readonly uploading = signal(false);
  protected readonly error = signal('');
  protected readonly errorText = errorText;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.abort?.abort());
  }

  protected async upload(input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    if (!file) return;
    this.uploading.set(true);
    await this.attempt(() => this.api.uploadNote(file));
    this.uploading.set(false);
    input.value = ''; // so the same file can be chosen again
  }

  protected remove(id: number): Promise<void> {
    return this.attempt(() => this.api.deleteNote(id));
  }

  protected stop(): void {
    this.abort?.abort();
  }

  protected async ask(): Promise<void> {
    const question = this.question().trim();
    if (!question || this.busy()) return;
    const abort = (this.abort = new AbortController());
    this.busy.set(true);
    this.error.set('');
    this.answer.set({ text: '', sources: [], cited: false, done: false });
    try {
      for await (const { event, data } of this.api.askNotes(question, abort.signal)) {
        if (event === 'delta') {
          this.answer.update((a) => a && { ...a, text: a.text + data.text });
        } else {
          // The server checked the citations, so its final text replaces the draft.
          const { answer: text, sources, cited } = data;
          this.answer.set({ text, sources, cited, done: true });
        }
      }
    } catch (error) {
      if (!abort.signal.aborted) this.error.set(errorText(error));
    } finally {
      this.busy.set(false);
    }
  }

  private async attempt(action: () => Promise<unknown>): Promise<void> {
    this.error.set('');
    try {
      await action();
      this.notes.reload();
    } catch (error) {
      this.error.set(errorText(error));
    }
  }
}
