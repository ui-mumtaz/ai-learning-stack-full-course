import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    title: 'Chat | StackMentor',
    loadComponent: () => import('./chat/chat').then((m) => m.Chat),
  },
  {
    path: 'plans',
    title: 'Study plans | StackMentor',
    loadComponent: () => import('./plans/plans').then((m) => m.Plans),
  },
  {
    path: 'notes',
    title: 'My notes | StackMentor',
    loadComponent: () => import('./notes/notes').then((m) => m.Notes),
  },
  { path: '**', redirectTo: '' },
];
