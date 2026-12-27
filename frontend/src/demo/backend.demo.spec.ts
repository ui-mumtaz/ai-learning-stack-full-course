import { readSse } from '../app/core/sse';
import { send } from './backend.demo';

const post = (path: string, body: unknown) =>
  send(path, { method: 'POST', body: JSON.stringify(body) });

describe('online demo', () => {
  it('adds an agent task only after approval, and only once', async () => {
    const plan = await (
      await post('/api/plans/generate', { goal: 'Test', days: 2, minutes_per_day: 30 })
    ).json();
    const run = await post('/api/agent/run', { plan_id: plan.id, request: 'signals' });
    const names = [];
    for await (const event of readSse(run.body!)) names.push(event.event);
    expect(names).toEqual(['step', 'step', 'proposal', 'done']);

    const count = async () => (await (await send('/api/plans')).json())[0].tasks.length;
    expect(await count()).toBe(2);
    const [proposal] = await (await send(`/api/plans/${plan.id}/proposals`)).json();
    expect((await post(`/api/proposals/${proposal.id}/approve`, {})).status).toBe(200);
    expect((await post(`/api/proposals/${proposal.id}/approve`, {})).status).toBe(409);
    expect(await count()).toBe(3);
  });

  it('answers from a note, or says that it found nothing', async () => {
    const last = async (question: string) => {
      let data: any;
      const response = await post('/api/notes/ask', { question });
      for await (const event of readSse(response.body!)) data = event.data;
      return data;
    };
    expect((await last('What does RAG mean?')).sources[0].note_name).toBe('rag-basics.md');
    expect((await last('sourdough bread')).cited).toBe(false);
  });
});
