import { Component, inject, signal } from '@angular/core';
import { ChatStore } from './chat-store';

@Component({
  selector: 'app-chat',
  templateUrl: './chat.html',
})
export class Chat {
  protected readonly store = inject(ChatStore);
  protected readonly text = signal('');
  protected readonly examples = [
    'What is a token?',
    'Explain Angular Signals with one example',
    'When should I use RAG?',
  ];

  protected send(text = this.text()): void {
    if (this.store.busy()) return;
    this.text.set('');
    void this.store.ask(text);
  }

  protected onEnter(event: Event): void {
    if ((event as KeyboardEvent).shiftKey) return; // Shift + Enter makes a new line
    event.preventDefault();
    this.send();
  }
}
