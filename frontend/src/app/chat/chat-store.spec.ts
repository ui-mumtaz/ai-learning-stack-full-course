import { TestBed } from '@angular/core/testing';
import { Api, ApiError } from '../core/api';
import { ChatEvent, ChatMessage } from '../core/models';
import { ChatStore } from './chat-store';

const delta = (text: string): ChatEvent => ({ event: 'delta', data: { text } });

describe('ChatStore', () => {
  const chat = vi.fn<(messages: ChatMessage[], signal: AbortSignal) => AsyncGenerator<ChatEvent>>();
  let store: ChatStore;

  beforeEach(() => {
    chat.mockReset();
    TestBed.configureTestingModule({ providers: [{ provide: Api, useValue: { chat } }] });
    store = TestBed.inject(ChatStore);
  });

  it('joins the parts of an answer', async () => {
    chat.mockImplementation(async function* () {
      yield delta('Hel');
      yield delta('lo');
    });
    await store.ask(' Hi ');
    expect(store.messages().map((m) => m.content)).toEqual(['Hi', 'Hello']);
    expect(store.busy()).toBe(false);
  });

  it('keeps the partial text after a failure, and retry replaces it', async () => {
    chat.mockImplementationOnce(async function* () {
      yield delta('Half');
      throw new ApiError('Rate limit');
    });
    await store.ask('Hi');
    expect(store.messages()[1]).toMatchObject({
      content: 'Half',
      state: 'failed',
      error: 'Rate limit',
    });

    chat.mockImplementationOnce(async function* () {
      yield delta('Full');
    });
    await store.retry();
    expect(store.messages().map((m) => m.content)).toEqual(['Hi', 'Full']);
    expect(chat.mock.calls[1][0]).toEqual([{ role: 'user', content: 'Hi' }]);
  });

  it('stops on request', async () => {
    chat.mockImplementation(async function* (_, signal) {
      yield delta('One');
      await new Promise((_resolve, reject) => {
        signal.addEventListener('abort', () => reject(signal.reason));
      });
    });
    const running = store.ask('Hi');
    await vi.waitFor(() => expect(store.messages()[1]?.content).toBe('One'));
    expect(store.busy()).toBe(true);
    store.stop();
    await running;
    expect(store.messages()[1]).toMatchObject({ content: 'One', state: 'stopped' });
  });

  it('sends at most 20 messages', async () => {
    chat.mockImplementation(async function* () {
      yield delta('ok');
    });
    for (let i = 0; i < 12; i++) await store.ask(`Question ${i}`);
    expect(chat.mock.lastCall![0]).toHaveLength(20);
    expect(chat.mock.lastCall![0].at(-1)?.content).toBe('Question 11');
  });
});
