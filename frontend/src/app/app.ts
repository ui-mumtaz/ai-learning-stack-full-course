import { Component, inject, resource } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Api } from './core/api';
import { isDemo } from './core/backend';

@Component({
  selector: 'app-root',
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  templateUrl: './app.html',
})
export class App {
  private readonly api = inject(Api);
  protected readonly isDemo = isDemo;
  protected readonly health = resource({ loader: () => this.api.health() });
}
