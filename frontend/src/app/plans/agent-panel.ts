import {
  Component,
  DestroyRef,
  effect,
  inject,
  input,
  output,
  resource,
  signal,
} from '@angular/core';
import { Api, errorText } from '../core/api';

const TOOL_LABELS: Record<string, string> = {
  list_tasks: 'Read the study plan',
  search_notes: 'Searched your notes',
  propose_task: 'Proposed a task',
};

@Component({
  selector: 'app-agent-panel',
  templateUrl: './agent-panel.html',
})
export class AgentPanel {
  private readonly api = inject(Api);
  private abort: AbortController | null = null;

  readonly planId = input.required<number>();
  readonly planChanged = output<void>();

  protected readonly proposals = resource({
    params: () => this.planId(),
    loader: ({ params }) => this.api.proposals(params),
  });
  protected readonly request = signal('');
  protected readonly steps = signal<{ label: string; ok: boolean }[]>([]);
  protected readonly summary = signal('');
  protected readonly busy = signal(false);
  protected readonly deciding = signal(false);
  protected readonly error = signal('');

  constructor() {
    inject(DestroyRef).onDestroy(() => this.stop());
    effect(() => {
      this.planId(); // another plan was opened
      this.stop();
      this.reset();
    });
  }

  protected stop(): void {
    this.abort?.abort();
  }

  protected async run(): Promise<void> {
    const request = this.request().trim();
    if (!request || this.busy()) return;
    const abort = (this.abort = new AbortController());
    this.reset();
    this.busy.set(true);
    try {
      for await (const { event, data } of this.api.runAgent(this.planId(), request, abort.signal)) {
        if (event === 'step') {
          const label = TOOL_LABELS[data.tool] ?? 'Asked for an unknown tool';
          this.steps.update((steps) => [...steps, { label, ok: data.ok }]);
        } else if (event === 'proposal') {
          this.proposals.update((list) => [...(list ?? []), data]);
        } else {
          this.summary.set(data.text);
        }
      }
    } catch (error) {
      if (!abort.signal.aborted) this.error.set(errorText(error));
    } finally {
      if (this.abort === abort) this.busy.set(false);
    }
  }

  protected async decide(id: number, decision: 'approve' | 'reject'): Promise<void> {
    this.deciding.set(true);
    this.error.set('');
    try {
      await this.api.decide(id, decision);
      if (decision === 'approve') this.planChanged.emit();
    } catch (error) {
      this.error.set(errorText(error));
    } finally {
      this.deciding.set(false);
      this.proposals.reload();
    }
  }

  private reset(): void {
    this.steps.set([]);
    this.summary.set('');
    this.error.set('');
    this.busy.set(false);
  }
}
