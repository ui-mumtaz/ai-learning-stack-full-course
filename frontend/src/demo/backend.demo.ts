/**
 * The online demo. It answers inside the browser with fixed rules.
 * There is no server, no database, no key and no AI model.
 */
import { Note, Plan, Proposal, Source, Task } from '../app/core/models';

export const isDemo = true;

const STEPS = ['Learn the idea', 'Build a small example', 'Explain it in your own words'];
const COMMON = new Set(
  'a an and are as at be by can do does for from how i in is it of on or our that the this to use was what when where which who why will with you your'.split(
    ' ',
  ),
);

let nextId = 1;
let plans: Plan[] = [];
let proposals: Proposal[] = [];
let notes: (Note & { chunks: string[] })[] = [];

const now = () => new Date().toISOString();
const json = (data: unknown, status = 200) => Response.json(data, { status });
const problem = (detail: string, status: number) => json({ detail }, status);
const words = (text: string) =>
  new Set(
    (text.toLowerCase().match(/[a-z0-9]+/g) ?? [])
      .filter((word) => !COMMON.has(word))
      .map((word) => word.replace(/s+$/, '')),
  );
const overlap = (a: Set<string>, b: Set<string>) => [...a].filter((word) => b.has(word)).length;

function addNote(name: string, text: string) {
  const chunks = text
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter((part) => part && !part.startsWith('#'));
  const note = { id: nextId++, name, created_at: now(), chunk_count: chunks.length, chunks };
  notes = [note, ...notes];
  return note;
}

addNote(
  'rag-basics.md',
  'RAG means retrieval augmented generation. The app first finds the useful parts of your documents, and then gives those parts to the model with the question.\n\nA citation shows which chunk supports an answer. The app must check every citation, because a model can name a source that does not exist.',
);

type Item = [event: string, data: unknown];

function stream(items: Item[], signal?: AbortSignal | null, delay = 35): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    async start(controller) {
      for (const [event, data] of items) {
        await new Promise((resolve) => setTimeout(resolve, delay));
        if (signal?.aborted) return controller.error(signal.reason);
        controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
      }
      controller.close();
    },
  });
  return new Response(body, { headers: { 'Content-Type': 'text/event-stream' } });
}

const deltas = (text: string): Item[] =>
  (text.match(/\S+\s*/g) ?? []).map((part) => ['delta', { text: part }]);

function ask(question: string, signal?: AbortSignal | null): Response {
  const wanted = words(question);
  const best = notes
    .flatMap((note) =>
      note.chunks.map((text) => ({ note, text, score: overlap(wanted, words(text)) })),
    )
    .sort((a, b) => b.score - a.score)[0];
  if (!best?.score) {
    return stream([
      ['done', { answer: 'I could not find this in your notes.', sources: [], cited: false }],
    ]);
  }
  const sentence = best.text
    .split(/(?<=[.!?])\s/)
    .sort((a, b) => overlap(wanted, words(b)) - overlap(wanted, words(a)))[0];
  const answer = `[Demo answer] Your notes say: ${sentence} [1]`;
  const source: Source = { number: 1, note_name: best.note.name, text: best.text, similarity: 0 };
  return stream([...deltas(answer), ['done', { answer, sources: [source], cited: true }]], signal);
}

function runAgent(planId: number, request: string, signal?: AbortSignal | null): Response {
  const proposal: Proposal = {
    id: nextId++,
    plan_id: planId,
    day: 1,
    title: `Review: ${request}`.slice(0, 160),
    minutes: 20,
    reason: '[Demo] Chosen by a fixed rule, not by a model.',
    status: 'pending',
  };
  proposals.push(proposal);
  return stream(
    [
      ['step', { step: 1, tool: 'list_tasks', ok: true }],
      ['step', { step: 2, tool: 'propose_task', ok: true }],
      ['proposal', proposal],
      [
        'done',
        { text: '[Demo answer] I proposed one task. Please approve or reject it.', stopped: false },
      ],
    ],
    signal,
    500,
  );
}

function decide(id: number, approve: boolean): Response {
  const proposal = proposals.find((item) => item.id === id);
  if (proposal?.status !== 'pending') return problem('This proposal is not waiting anymore.', 409);
  proposal.status = approve ? 'approved' : 'rejected';
  const plan = plans.find((item) => item.id === proposal.plan_id);
  if (approve && plan) {
    const { day, title, minutes } = proposal;
    plan.tasks = [...plan.tasks, { id: nextId++, day, title, minutes, done: false }].sort(
      (a, b) => a.day - b.day || a.id - b.id,
    );
  }
  return json(proposal);
}

export async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const { body, signal } = init;
  const method = init.method ?? 'GET';
  const data = typeof body === 'string' ? JSON.parse(body) : {};
  const id = Number(path.match(/\d+/)?.[0]);
  const route = `${method} ${path.replace(/\d+/, ':id')}`;

  switch (route) {
    case 'GET /api/health':
      return json({ status: 'ok', ai_provider: 'mock', embedding_provider: 'mock' });
    case 'POST /api/chat': {
      const question = data.messages.at(-1).content;
      const text = `[Demo answer] You asked: "${question}". This online demo has no AI model. Run StackMentor on your computer with your own key to get a real answer.`;
      return stream([...deltas(text), ['done', {}]], signal);
    }
    case 'GET /api/plans':
      return json(plans);
    case 'POST /api/plans/generate': {
      const tasks: Task[] = Array.from({ length: data.days }, (_, index) => ({
        id: nextId++,
        day: index + 1,
        title: STEPS[index % STEPS.length],
        minutes: data.minutes_per_day,
        done: false,
      }));
      const plan = {
        id: nextId++,
        title: '[Demo] Study plan',
        goal: data.goal,
        created_at: now(),
        tasks,
      };
      plans = [plan, ...plans];
      return json(plan, 201);
    }
    case 'DELETE /api/plans/:id':
      plans = plans.filter((plan) => plan.id !== id);
      return new Response(null, { status: 204 });
    case 'PATCH /api/tasks/:id': {
      const task = plans.flatMap((plan) => plan.tasks).find((item) => item.id === id);
      if (!task) return problem('Task not found.', 404);
      task.done = data.done;
      return json(task);
    }
    case 'GET /api/plans/:id/proposals':
      return json(proposals.filter((item) => item.plan_id === id && item.status === 'pending'));
    case 'POST /api/agent/run':
      return runAgent(data.plan_id, data.request, signal);
    case 'POST /api/proposals/:id/approve':
      return decide(id, true);
    case 'POST /api/proposals/:id/reject':
      return decide(id, false);
    case 'GET /api/notes':
      return json(notes);
    case 'POST /api/notes': {
      const file = (body as FormData).get('file') as File;
      if (!/\.(txt|md)$/i.test(file.name)) return problem('Please upload a .txt or .md file.', 415);
      if (file.size > 200_000) return problem('The file is larger than 200 KB.', 413);
      const text = await file.text();
      return text.trim() ? json(addNote(file.name, text), 201) : problem('The file is empty.', 422);
    }
    case 'DELETE /api/notes/:id':
      notes = notes.filter((note) => note.id !== id);
      return new Response(null, { status: 204 });
    case 'POST /api/notes/ask':
      return ask(data.question, signal);
    default:
      return problem('Not found.', 404);
  }
}
