import { TestBed } from '@angular/core/testing';
import { Api } from '../core/api';
import { Proposal } from '../core/models';
import { AgentPanel } from './agent-panel';

const PROPOSAL: Proposal = {
  id: 7,
  plan_id: 1,
  day: 1,
  title: 'Write a test',
  minutes: 20,
  reason: 'Practice',
  status: 'pending',
};

describe('AgentPanel', () => {
  async function setup() {
    const api = {
      proposals: vi.fn().mockResolvedValueOnce([PROPOSAL]).mockResolvedValue([]),
      decide: vi.fn().mockResolvedValue(PROPOSAL),
    };
    TestBed.configureTestingModule({ providers: [{ provide: Api, useValue: api }] });
    const fixture = TestBed.createComponent(AgentPanel);
    const changed = vi.fn();
    fixture.componentInstance.planChanged.subscribe(changed);
    fixture.componentRef.setInput('planId', 1);
    await fixture.whenStable();
    const click = async (label: string) => {
      const buttons: HTMLButtonElement[] = [...fixture.nativeElement.querySelectorAll('button')];
      buttons.find((button) => button.textContent?.trim() === label)!.click();
      await fixture.whenStable();
    };
    return { api, changed, click, page: fixture.nativeElement as HTMLElement };
  }

  it('does nothing until the user decides', async () => {
    const { api, changed, page } = await setup();
    expect(page.textContent).toContain('Write a test');
    expect(api.decide).not.toHaveBeenCalled();
    expect(changed).not.toHaveBeenCalled();
  });

  it('approves and asks the page to reload the plan', async () => {
    const { api, changed, click, page } = await setup();
    await click('Approve');
    expect(api.decide).toHaveBeenCalledWith(7, 'approve');
    expect(changed).toHaveBeenCalledOnce();
    expect(page.textContent).not.toContain('Write a test');
  });

  it('rejects without changing the plan', async () => {
    const { api, changed, click } = await setup();
    await click('Reject');
    expect(api.decide).toHaveBeenCalledWith(7, 'reject');
    expect(changed).not.toHaveBeenCalled();
  });
});
