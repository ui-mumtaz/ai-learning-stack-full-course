import { readSse } from './sse';

function body(...parts: Uint8Array[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      parts.forEach((part) => controller.enqueue(part));
      controller.close();
    },
  });
}

describe('readSse', () => {
  it('gives the same events wherever the network cuts the text', async () => {
    const text =
      ': ping\n\nevent: delta\r\ndata: {"text":"Café 😀"}\r\n\r\nevent: done\ndata: {}\n\n';
    const bytes = new TextEncoder().encode(text);
    for (let cut = 0; cut <= bytes.length; cut++) {
      const events = [];
      for await (const event of readSse(body(bytes.slice(0, cut), bytes.slice(cut)))) {
        events.push(event);
      }
      expect(events).toEqual([
        { event: 'delta', data: { text: 'Café 😀' } },
        { event: 'done', data: {} },
      ]);
    }
  });
});
