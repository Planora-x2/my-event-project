import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { AuthService } from '../../services/auth/auth';
import { InteractionService } from '../../services/interaction/interaction';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-ai-assistant',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './ai-assistant.html',
  styleUrl: './ai-assistant.css'
})
export class AiAssistantComponent implements OnInit {
  currentUser: any = null;
  sessionId: number | null = null;
  config: any = null;
  showSettings = false;

  messages: { me: boolean; text: string; actions?: any[]; vendors?: any[]; provider?: string }[] = [];
  query = '';
  loading = false;

  // Admin editable config fields
  cfgProvider = 'auto';
  cfgGeminiModel = 'gemini-2.5-flash';
  cfgOpenaiModel = 'gpt-4o-mini';
  cfgOpenaiBase = 'https://api.openai.com/v1';
  cfgSystemPrompt = '';

  constructor(
    private authService: AuthService,
    private interactionService: InteractionService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.authService.currentUser$.subscribe(u => this.currentUser = u);
    this.loadConfig();
    this.loadHistory();
  }

  loadConfig() {
    this.interactionService.getAIConfig().subscribe(cfg => {
      this.config = cfg;
      this.cfgProvider = cfg.configured_provider || 'auto';
      this.cfgGeminiModel = cfg.gemini_model || 'gemini-2.5-flash';
      this.cfgOpenaiModel = cfg.openai_model || 'gpt-4o-mini';
      this.cfgOpenaiBase = cfg.openai_base_url || 'https://api.openai.com/v1';
      this.cfgSystemPrompt = cfg.system_prompt || '';
    });
  }

  loadHistory() {
    this.interactionService.getAIHistory().subscribe({
      next: (res) => {
        this.sessionId = res.session_id;
        this.messages = (res.turns || []).map((t: any) => ({
          me: t.role === 'user',
          text: t.message,
          actions: t.actions_taken || [],
          vendors: t.vendors || [],
          provider: t.provider
        }));
      },
      error: () => {}
    });
  }

  get quickPrompts(): string[] {
    const role = this.currentUser?.role || 'USER';
    if (role === 'CLIENT') {
      return [
        'Show my vendor workspace summary',
        'Accept pending enquiry',
        'Block 2026-12-25',
        'List my enquiries'
      ];
    }
    if (role === 'ADMIN') {
      return [
        'Show platform overview',
        'Approve pending subscription',
        'List my enquiries',
        'Search verified vendors'
      ];
    }
    return [
      'Plan my entire wedding for 2027-02-14 with $12000 budget',
      'Show my planning summary',
      'Auto assign seating',
      'Find photography vendors'
    ];
  }

  ask(prompt: string) {
    const q = prompt.trim();
    if (!q || this.loading) return;
    this.messages.push({ me: true, text: q });
    this.query = '';
    this.loading = true;
    this.interactionService.sendToAI(q, this.sessionId).subscribe({
      next: (res) => {
        this.loading = false;
        this.sessionId = res.session_id;
        this.messages.push({
          me: false,
          text: res.response,
          actions: res.actions_taken || [],
          vendors: res.vendors || [],
          provider: res.provider
        });
      },
      error: () => {
        this.loading = false;
        this.messages.push({ me: false, text: 'Could not reach AI agent right now.' });
      }
    });
  }

  resetSession() {
    this.interactionService.resetAISession().subscribe(() => {
      this.sessionId = null;
      this.messages = [];
      this.toast.show('AI conversation reset');
    });
  }

  saveConfig() {
    this.interactionService.updateAIConfig({
      provider: this.cfgProvider,
      gemini_model: this.cfgGeminiModel,
      openai_model: this.cfgOpenaiModel,
      openai_base_url: this.cfgOpenaiBase,
      system_prompt: this.cfgSystemPrompt
    }).subscribe(cfg => {
      this.config = cfg;
      this.toast.show('AI model configuration saved');
    });
  }
}
