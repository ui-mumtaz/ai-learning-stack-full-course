import { Component, computed, inject, resource, signal } from '@angular/core';
import { FormField, form, max, maxLength, min, minLength, required } from '@angular/forms/signals';
import { Api, errorText } from '../core/api';
import { PlanRequest, Task } from '../core/models';
import { AgentPanel } from './agent-panel';

@Component({
  selector: 'app-plans',
  imports: [AgentPanel, FormField],
  templateUrl: './plans.html',
})
export class Plans {
  private readonly api = inject(Api);

  protected readonly plans = resource({ loader: () => this.api.plans() });
  protected readonly chosenId = signal<number | null>(null);
  protected readonly plan = computed(() => {
    const plans = this.plans.hasValue() ? this.plans.value() : [];
    return plans.find((plan) => plan.id === this.chosenId()) ?? plans[0];
  });
  protected readonly finished = computed(
    () => this.plan()?.tasks.filter((task) => task.done).length ?? 0,
  );

  private readonly model = signal<PlanRequest>({ goal: '', days: 5, minutes_per_day: 45 });
  protected readonly planForm = form(this.model, (path) => {
    required(path.goal);
    minLength(path.goal, 3);
    maxLength(path.goal, 300);
    min(path.days, 1);
    max(path.days, 14);
    min(path.minutes_per_day, 15);
    max(path.minutes_per_day, 240);
  });
  protected readonly creating = signal(false);
  protected readonly error = signal('');
  protected readonly errorText = errorText;

  protected async create(): Promise<void> {
    if (this.creating() || this.planForm().invalid()) return;
    this.creating.set(true);
    await this.attempt(async () => {
      const plan = await this.api.generatePlan(this.model());
      this.chosenId.set(plan.id);
      this.model.update((model) => ({ ...model, goal: '' }));
    });
    this.creating.set(false);
  }

  protected mark(task: Task, done: boolean): Promise<void> {
    return this.attempt(() => this.api.markTask(task.id, done));
  }

  protected remove(id: number): Promise<void> {
    return this.attempt(() => this.api.deletePlan(id));
  }

  private async attempt(action: () => Promise<unknown>): Promise<void> {
    this.error.set('');
    try {
      await action();
    } catch (error) {
      this.error.set(errorText(error));
    }
    this.plans.reload();
  }
}
