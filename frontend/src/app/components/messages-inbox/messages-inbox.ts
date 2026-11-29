import { Component, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../services/auth/auth';
import { EventService } from '../../services/event/event';
import { InteractionService } from '../../services/interaction/interaction';
import { ToastService } from '../../services/toast/toast';

interface ChatThread {
  room: string;
  title: string;
  kind: 'Enquiry' | 'Support';
  status?: string;
  receiverId?: number;
}

@Component({
  selector: 'app-messages-inbox',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Messages</h1>
    <p class="sub">Enquiry conversations and support in one place.</p>

    <div class="card ib" style="padding: 0; overflow: hidden;">
      <aside style="border-right: 1px solid var(--border);">
        <div *ngIf="threads.length === 0" class="empty">
          No conversations yet. Send an enquiry to start one.
        </div>
        <button
          type="button"
          class="tb"
          *ngFor="let t of threads"
          [attr.aria-current]="activeThread?.room === t.room"
          (click)="selectThread(t)">
          <b>{{ t.title }}</b><br />
          <small style="color: var(--text-muted);">{{ t.kind }}</small>
        </button>
      </aside>

      <div style="display: flex; flex-direction: column;">
        <ng-container *ngIf="activeThread; else noThread">
          <div class="msgs">
            <div *ngIf="messages.length === 0" class="empty">No messages yet.</div>
            <div *ngFor="let m of messages" class="b" [class.me]="m.sender_name === currentUser?.username">
              <div>{{ m.message }}</div>
              <small style="opacity: 0.75;">
                {{ m.channel || 'In-app' }}<ng-container *ngIf="m.sender_name === currentUser?.username"> · {{ m.delivery_status || 'Sent' }}</ng-container>
              </small>
            </div>
          </div>

          <div class="chips" style="padding: 0 12px; margin-bottom: 8px;" *ngIf="currentUser?.role === 'CLIENT' && activeThread.kind === 'Enquiry'">
            <button type="button" class="chip" (click)="useTemplate('Here is our quote for your event. Please review and accept it in the app.')">Share quote</button>
            <button type="button" class="chip" (click)="useTemplate('Can we meet this week to confirm the details?')">Confirm meeting</button>
            <button type="button" class="chip" (click)="useTemplate('Could you share your event date so we can check availability?')">Ask for event date</button>
          </div>

          <div style="display: flex; gap: 8px; padding: 12px; border-top: 1px solid var(--border);">
            <input type="text" [(ngModel)]="draft" (keyup.enter)="send()" placeholder="Type a message" style="flex: 1;" />
            <select [(ngModel)]="channel" style="width: auto;">
              <option value="In-app">In-app</option>
              <option value="Email">Email</option>
              <option value="SMS">SMS</option>
              <option value="WhatsApp">WhatsApp</option>
            </select>
            <button type="button" class="btn" (click)="send()">Send</button>
          </div>
        </ng-container>

        <ng-template #noThread>
          <div class="empty">Select a conversation.</div>
        </ng-template>
      </div>

      <aside style="border-left: 1px solid var(--border); padding: 16px;">
        <h3>Notify me by</h3>
        <label class="ck">
          <input type="checkbox" [checked]="currentUser?.notify_email" (change)="togglePref('notify_email', $event)" />
          Email
        </label>
        <label class="ck">
          <input type="checkbox" [checked]="currentUser?.notify_sms" (change)="togglePref('notify_sms', $event)" />
          SMS
        </label>
        <label class="ck">
          <input type="checkbox" [checked]="currentUser?.notify_whatsapp" (change)="togglePref('notify_whatsapp', $event)" />
          WhatsApp
        </label>
        <p class="sub" style="font-size: 12px;">
          Email, SMS and WhatsApp delivery integrates with your configured messaging provider.
        </p>
        <ng-container *ngIf="activeThread?.status">
          <hr style="border: 0; border-top: 1px solid var(--border); margin: 12px 0;" />
          <b>{{ activeThread?.title }}</b><br />
          <small style="color: var(--text-muted);">Stage: {{ activeThread?.status }}</small>
        </ng-container>
      </aside>
    </div>
  `
})
export class MessagesInboxComponent implements OnInit, OnDestroy {
  currentUser: any = null;
  threads: ChatThread[] = [];
  activeThread: ChatThread | null = null;
  messages: any[] = [];
  draft = '';
  channel = 'In-app';

  constructor(
    private authService: AuthService,
    private eventService: EventService,
    private interactionService: InteractionService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.authService.currentUser$.subscribe(user => {
      this.currentUser = user;
      if (user) this.buildThreads(user);
    });
  }

  ngOnDestroy() {
    this.interactionService.disconnectChat();
  }

  buildThreads(user: any) {
    const list: ChatThread[] = [];
    if (user.role === 'USER' || user.role === 'CLIENT') {
      this.eventService.getEnquiries().subscribe(enqs => {
        for (const e of enqs) {
          list.push({
            room: `enq_${e.id}`,
            title: e.event_details?.title || `Enquiry #${e.id}`,
            kind: 'Enquiry',
            status: e.status,
            receiverId: user.role === 'USER' ? e.event_details?.client : e.user
          });
        }
        if (user.role === 'CLIENT') {
          list.push({ room: `support_${user.pk || user.id}`, title: 'Eternally Yours support', kind: 'Support' });
        }
        this.threads = list;
        if (!this.activeThread && list.length) this.selectThread(list[0]);
      });
    } else if (user.role === 'ADMIN') {
      this.authService.getAdminUsers().subscribe(users => {
        for (const u of users.filter(x => x.role === 'CLIENT')) {
          list.push({
            room: `support_${u.pk || u.id}`,
            title: u.username,
            kind: 'Support',
            receiverId: u.pk || u.id
          });
        }
        this.threads = list;
        if (!this.activeThread && list.length) this.selectThread(list[0]);
      });
    }
  }

  selectThread(t: ChatThread) {
    this.activeThread = t;
    this.interactionService.getMessages(t.room).subscribe(msgs => {
      this.messages = msgs;
      this.interactionService.markMessagesRead(t.room).subscribe({ error: () => {} });
    });
    this.interactionService.connectToChat(t.room, (wsMsg) => {
      if (wsMsg.sender_name !== this.currentUser?.username) {
        this.messages.push({
          message: wsMsg.message,
          sender_name: wsMsg.sender_name,
          channel: 'In-app',
          delivery_status: 'Received'
        });
      }
    });
  }

  useTemplate(text: string) {
    this.draft = text;
  }

  send() {
    if (!this.draft.trim() || !this.activeThread) return;
    const text = this.draft.trim();
    this.draft = '';
    this.interactionService.sendMessage(this.activeThread.room, text, this.activeThread.receiverId, this.channel).subscribe(saved => {
      this.messages.push(saved);
      if (this.channel !== 'In-app') {
        this.toast.show(`Sent via ${this.channel}`);
      }
    });
  }

  togglePref(field: string, evt: any) {
    this.authService.updateUserPreferences({ [field]: evt.target.checked }).subscribe(() => {
      this.toast.show('Preference updated');
    });
  }
}
