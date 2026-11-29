import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import {
  PlanningService,
  PlanningChecklist,
  ChecklistItem,
  TimelineMilestone,
  EnquiryStatus,
  WeddingCeremony,
  PlanningDocument,
  EventGroup,
  PlanningComment,
  PlanningActivity,
} from '../../services/planning/planning.service';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { SavedVendorService } from '../../services/saved-vendor/saved-vendor';
import { ToastService } from '../../services/toast/toast';
import { API_BASE } from '../../constants';

type PlanTab = 'overview' | 'checklists' | 'timeline' | 'vendors' | 'events' | 'documents' | 'family';
type TimelineViewMode = 'chronological' | 'calendar' | 'list';

@Component({
  selector: 'app-planning-dashboard',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './planning-dashboard.html',
  styleUrl: './planning-dashboard.css',
})
export class PlanningDashboardComponent implements OnInit {
  activeTab: PlanTab = 'overview';
  today = this.toIsoDate(new Date());

  // Overview & Workspace
  overview: any = null;
  workspaces: EventGroup[] = [];
  activeWorkspace: EventGroup | null = null;
  activities: PlanningActivity[] = [];
  wsComments: PlanningComment[] = [];
  newWsComment = '';

  // Checklists & Filters
  checklists: PlanningChecklist[] = [];
  newChecklistTitle = '';
  newChecklistCategory = 'General';
  newChecklistCeremony: number | null = null;
  checklistCategories = ['General', 'Venue', 'Attire & Jewellery', 'Photography', 'Catering', 'Decor', 'Invitations', 'Rituals', 'Hospitality', 'Custom'];

  // New Task form
  newTaskChecklistId: number | null = null;
  newTaskTitle = '';
  newTaskDesc = '';
  newTaskDue = '';
  newTaskPriority: 'HIGH' | 'MEDIUM' | 'LOW' = 'MEDIUM';
  newTaskAssignee = '';
  newTaskCeremony: number | null = null;

  // Task Filters & Selection
  taskSearch = '';
  taskStatusFilter: 'all' | 'pending' | 'completed' | 'overdue' = 'all';
  taskPriorityFilter = 'ALL';
  taskCategoryFilter = 'ALL';
  taskAssigneeFilter = '';
  taskCeremonyFilter: number | 'ALL' = 'ALL';
  selectedTaskIds = new Set<number>();
  expandedTaskId: number | null = null;
  newSubtaskTitle = '';
  taskComments: Record<number, PlanningComment[]> = {};
  newTaskComment: Record<number, string> = {};

  // Timeline
  milestones: TimelineMilestone[] = [];
  timelineView: TimelineViewMode = 'chronological';
  timelineCeremonyFilter: number | 'ALL' = 'ALL';
  newMilestoneTitle = '';
  newMilestoneDate = '';
  newMilestoneCategory = 'General';
  newMilestoneReminder = 7;
  newMilestoneCeremony: number | null = null;
  newMilestoneDesc = '';
  weddingDate = '2027-02-14';
  calendarCursor = new Date();

  // Ceremonies (Multi-event)
  ceremonies: WeddingCeremony[] = [];
  ceremonyTypes = ['ENGAGEMENT', 'MEHNDI', 'HALDI', 'SANGEET', 'WEDDING', 'RECEPTION', 'CUSTOM'];
  newCeremony: Partial<WeddingCeremony> = {
    event_type: 'HALDI',
    title: '',
    event_date: '',
    start_time: '10:00',
    venue_name: '',
    guest_estimate: 100,
    budget_allocation: 0,
    schedule_notes: '',
  };
  editingCeremonyId: number | null = null;
  vendorAssignSelection: Record<number, number | null> = {};

  // Vendors & Enquiries
  inquiries: EnquiryStatus[] = [];
  savedVendorCards: any[] = [];
  compareEnquiryIds = new Set<number>();
  chatHistoryByEnquiry: Record<number, any[]> = {};
  openChatEnquiryId: number | null = null;
  stages = ['Sent', 'Responded', 'Quoted', 'Confirmed', 'Completed'];

  // Documents
  documents: PlanningDocument[] = [];
  docFilter = 'ALL';
  newDocTitle = '';
  newDocType = 'QUOTATION';
  newDocEnquiryId: number | null = null;
  newDocCeremonyId: number | null = null;
  newDocUrl = '';
  newDocNotes = '';
  selectedFile: File | null = null;

  // Family Collaboration
  inviteIdentifier = '';
  inviteRole = 'FAMILY';

  // Deposit Payment Modal
  activeEnquiry: EnquiryStatus | null = null;
  payMethod: 'UPI' | 'CARD' | 'NB' = 'UPI';
  upiId = '';
  cardNumber = '';
  cardExp = '';
  cardCvv = '';
  payError = '';
  payBusy = false;

  constructor(
    private planningService: PlanningService,
    public eventService: EventService,
    public authService: AuthService,
    public savedVendorService: SavedVendorService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadAll();
  }

  loadAll() {
    this.planningService.getOverview().subscribe((ov) => {
      this.overview = ov;
      if (ov?.workspace?.wedding_date) {
        this.weddingDate = ov.workspace.wedding_date;
      }
    });
    this.planningService.getChecklists().subscribe((data) => {
      this.checklists = data;
      if (data.length && !this.newTaskChecklistId) {
        this.newTaskChecklistId = data[0].id ?? null;
      }
    });
    this.planningService.getMilestones().subscribe((data) => (this.milestones = data));
    this.planningService.getCeremonies().subscribe((data) => (this.ceremonies = data));
    this.planningService.getInquiries().subscribe((data) => (this.inquiries = data));
    this.planningService.getDocuments(this.docFilter).subscribe((data) => (this.documents = data));
    this.planningService.getActivities().subscribe((data) => (this.activities = data));
    this.planningService.getComments('workspace', 0).subscribe((data) => (this.wsComments = data));
    this.planningService.getWorkspaces().subscribe((ws) => {
      this.workspaces = ws;
      this.activeWorkspace = ws[0] || null;
    });
    this.loadSavedVendors();
  }

  private loadSavedVendors() {
    const savedIds = this.savedVendorService.getSavedEvents();
    if (!savedIds.length) {
      this.savedVendorCards = [];
      return;
    }
    this.eventService.getEvents().subscribe((evs) => {
      this.savedVendorCards = evs.filter((e) => savedIds.includes(e.id));
    });
  }

  // Local safe date parsing (avoids timezone day shift)
  toIsoDate(d: Date): string {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  formatLocalDate(iso: string | null | undefined): string {
    if (!iso) return 'Unscheduled';
    const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
    if (!y || !m || !d) return iso;
    return new Date(y, m - 1, d).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  }

  daysDeltaLabel(iso: string | null | undefined): string {
    if (!iso) return '';
    const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
    const [ty, tm, td] = this.today.split('-').map(Number);
    const diff = Math.round((new Date(y, m - 1, d).getTime() - new Date(ty, tm - 1, td).getTime()) / 86400000);
    if (diff < 0) return `${Math.abs(diff)}d overdue`;
    if (diff === 0) return 'Due today';
    return `In ${diff}d`;
  }

  // ==================== CHECKLISTS ====================
  seedDefaults() {
    this.planningService.seedDefaultChecklists().subscribe((res) => {
      this.checklists = res.checklists || [];
      if (this.checklists.length) this.newTaskChecklistId = this.checklists[0].id ?? null;
      this.refreshOverviewAndActivity();
      this.toast.show('Starter wedding checklists added');
    });
  }

  createChecklist() {
    if (!this.newChecklistTitle.trim()) return;
    this.planningService
      .createChecklist({
        title: this.newChecklistTitle.trim(),
        category: this.newChecklistCategory,
        ceremony: this.newChecklistCeremony,
      })
      .subscribe((cl) => {
        cl.items = [];
        this.checklists.push(cl);
        this.newTaskChecklistId = cl.id ?? null;
        this.newChecklistTitle = '';
        this.toast.show('Checklist category created');
      });
  }

  addTask() {
    const cid = this.newTaskChecklistId || this.checklists[0]?.id;
    if (!cid || !this.newTaskTitle.trim()) {
      this.toast.show('Select a checklist and enter a task title', 'warning');
      return;
    }
    this.planningService
      .addChecklistItem(cid, {
        title: this.newTaskTitle.trim(),
        description: this.newTaskDesc.trim(),
        due_date: this.newTaskDue || null,
        priority: this.newTaskPriority,
        assignee_name: this.newTaskAssignee.trim(),
        ceremony: this.newTaskCeremony,
      })
      .subscribe((item) => {
        const cl = this.checklists.find((c) => c.id === cid);
        if (cl) {
          cl.items = cl.items || [];
          cl.items.push(item);
        }
        this.newTaskTitle = '';
        this.newTaskDesc = '';
        this.newTaskDue = '';
        this.newTaskAssignee = '';
        this.refreshOverviewAndActivity();
        this.toast.show('Task added');
      });
  }

  get allChecklistItems(): ChecklistItem[] {
    return this.checklists.flatMap((cl) =>
      (cl.items || []).map((it) => ({
        ...it,
        checklist_title: it.checklist_title || cl.title,
        category: it.category || cl.category || 'General',
      }))
    );
  }

  get filteredTasks(): ChecklistItem[] {
    const q = this.taskSearch.trim().toLowerCase();
    const asg = this.taskAssigneeFilter.trim().toLowerCase();
    return this.allChecklistItems.filter((t) => {
      if (this.taskStatusFilter === 'completed' && !t.is_completed) return false;
      if (this.taskStatusFilter === 'pending' && t.is_completed) return false;
      if (this.taskStatusFilter === 'overdue' && (t.is_completed || !t.due_date || t.due_date >= this.today)) return false;
      if (this.taskPriorityFilter !== 'ALL' && (t.priority || 'MEDIUM') !== this.taskPriorityFilter) return false;
      if (this.taskCategoryFilter !== 'ALL' && (t.category || 'General') !== this.taskCategoryFilter) return false;
      if (this.taskCeremonyFilter !== 'ALL' && t.ceremony !== this.taskCeremonyFilter) return false;
      if (asg && !(t.assignee_name || '').toLowerCase().includes(asg)) return false;
      if (q && !`${t.title} ${t.description || ''} ${t.assignee_name || ''} ${t.category || ''}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }

  toggleTaskSelection(id?: number) {
    if (!id) return;
    if (this.selectedTaskIds.has(id)) this.selectedTaskIds.delete(id);
    else this.selectedTaskIds.add(id);
  }

  toggleTaskDone(item: ChecklistItem) {
    if (!item.id) return;
    this.planningService.updateChecklistItem(item.id, { is_completed: !item.is_completed }).subscribe((u) => {
      this.patchLocalItem(u);
      this.refreshOverviewAndActivity();
    });
  }

  saveTaskEdits(item: ChecklistItem) {
    if (!item.id) return;
    this.planningService
      .updateChecklistItem(item.id, {
        title: item.title,
        description: item.description || '',
        due_date: item.due_date || null,
        priority: item.priority || 'MEDIUM',
        assignee_name: item.assignee_name || '',
        ceremony: item.ceremony || null,
        subtasks: item.subtasks || [],
      })
      .subscribe((u) => {
        this.patchLocalItem(u);
        this.toast.show('Task saved');
      });
  }

  deleteTask(item: ChecklistItem) {
    if (!item.id) return;
    this.planningService.deleteChecklistItem(item.id).subscribe(() => {
      for (const cl of this.checklists) {
        cl.items = (cl.items || []).filter((x) => x.id !== item.id);
      }
      this.selectedTaskIds.delete(item.id!);
      this.refreshOverviewAndActivity();
      this.toast.show('Task removed');
    });
  }

  runBulkAction(action: 'complete' | 'reopen' | 'delete' | 'priority', priority?: string) {
    const ids = [...this.selectedTaskIds];
    if (!ids.length) return;
    this.planningService.bulkChecklistAction(ids, action, priority ? { priority } : {}).subscribe(() => {
      this.selectedTaskIds.clear();
      this.loadAll();
      this.toast.show('Bulk action applied');
    });
  }

  moveTask(item: ChecklistItem, direction: -1 | 1) {
    const cl = this.checklists.find((c) => c.id === item.checklist);
    if (!cl?.items || !item.id) return;
    const idx = cl.items.findIndex((x) => x.id === item.id);
    const target = idx + direction;
    if (idx < 0 || target < 0 || target >= cl.items.length) return;
    const arr = [...cl.items];
    [arr[idx], arr[target]] = [arr[target], arr[idx]];
    cl.items = arr;
    const orderedIds = arr.map((x) => x.id!).filter(Boolean);
    this.planningService.reorderChecklistItems(orderedIds).subscribe();
  }

  addSubtask(item: ChecklistItem) {
    if (!this.newSubtaskTitle.trim() || !item.id) return;
    const next = [...(item.subtasks || []), { id: String(Date.now()), title: this.newSubtaskTitle.trim(), is_completed: false }];
    item.subtasks = next;
    this.newSubtaskTitle = '';
    this.saveTaskEdits(item);
  }

  toggleSubtask(item: ChecklistItem, subId: string) {
    item.subtasks = (item.subtasks || []).map((s) => (s.id === subId ? { ...s, is_completed: !s.is_completed } : s));
    this.saveTaskEdits(item);
  }

  toggleExpandTask(item: ChecklistItem) {
    if (!item.id) return;
    this.expandedTaskId = this.expandedTaskId === item.id ? null : item.id;
    if (this.expandedTaskId === item.id && !this.taskComments[item.id]) {
      this.planningService.getComments('checklist_item', item.id).subscribe((c) => (this.taskComments[item.id!] = c));
    }
  }

  postTaskComment(item: ChecklistItem) {
    if (!item.id) return;
    const body = (this.newTaskComment[item.id] || '').trim();
    if (!body) return;
    this.planningService.addComment(body, 'checklist_item', item.id).subscribe((c) => {
      this.taskComments[item.id!] = [c, ...(this.taskComments[item.id!] || [])];
      this.newTaskComment[item.id!] = '';
      this.refreshOverviewAndActivity();
    });
  }

  private patchLocalItem(u: ChecklistItem) {
    for (const cl of this.checklists) {
      const idx = (cl.items || []).findIndex((x) => x.id === u.id);
      if (idx >= 0 && cl.items) cl.items[idx] = { ...cl.items[idx], ...u };
    }
  }

  // ==================== TIMELINE & CALENDAR ====================
  get filteredMilestones(): TimelineMilestone[] {
    if (this.timelineCeremonyFilter === 'ALL') return this.milestones;
    return this.milestones.filter((m) => m.ceremony === this.timelineCeremonyFilter);
  }

  get calendarMonthLabel(): string {
    return this.calendarCursor.toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
  }

  shiftCalendar(deltaMonths: number) {
    const d = new Date(this.calendarCursor);
    d.setMonth(d.getMonth() + deltaMonths);
    this.calendarCursor = d;
  }

  get calendarCells(): { day: number | null; iso: string; items: TimelineMilestone[] }[] {
    const y = this.calendarCursor.getFullYear();
    const m = this.calendarCursor.getMonth();
    const firstDow = new Date(y, m, 1).getDay();
    const daysInMonth = new Date(y, m + 1, 0).getDate();
    const cells: { day: number | null; iso: string; items: TimelineMilestone[] }[] = [];
    for (let i = 0; i < firstDow; i++) cells.push({ day: null, iso: '', items: [] });
    for (let day = 1; day <= daysInMonth; day++) {
      const iso = `${y}-${String(m + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      const items = this.filteredMilestones.filter((ms) => ms.due_date === iso);
      cells.push({ day, iso, items });
    }
    return cells;
  }

  createMilestone() {
    if (!this.newMilestoneTitle.trim() || !this.newMilestoneDate) {
      this.toast.show('Add a milestone title and date', 'warning');
      return;
    }
    this.planningService
      .createMilestone({
        title: this.newMilestoneTitle.trim(),
        due_date: this.newMilestoneDate,
        category: this.newMilestoneCategory,
        ceremony: this.newMilestoneCeremony,
        reminder_days_before: this.newMilestoneReminder,
        description: this.newMilestoneDesc.trim(),
      })
      .subscribe((m) => {
        this.milestones.push(m);
        this.milestones.sort((a, b) => (a.due_date || '').localeCompare(b.due_date || ''));
        this.newMilestoneTitle = '';
        this.newMilestoneDate = '';
        this.newMilestoneDesc = '';
        this.refreshOverviewAndActivity();
        this.toast.show('Milestone added');
      });
  }

  toggleMilestone(m: TimelineMilestone) {
    if (!m.id) return;
    this.planningService.updateMilestone(m.id, { is_completed: !m.is_completed }).subscribe((u) => {
      m.is_completed = u.is_completed;
      this.refreshOverviewAndActivity();
    });
  }

  deleteMilestone(m: TimelineMilestone) {
    if (!m.id) return;
    this.planningService.deleteMilestone(m.id).subscribe(() => {
      this.milestones = this.milestones.filter((x) => x.id !== m.id);
      this.refreshOverviewAndActivity();
    });
  }

  generateTimeline() {
    this.planningService.generateTimelineFromDate(this.weddingDate).subscribe((all) => {
      this.milestones = all;
      this.refreshOverviewAndActivity();
      this.toast.show('Timeline & ceremony milestones synced');
    });
  }

  // ==================== MULTI-EVENT CEREMONIES ====================
  saveCeremony() {
    if (!this.newCeremony.title?.trim()) {
      this.toast.show('Enter a ceremony name', 'warning');
      return;
    }
    const payload: Partial<WeddingCeremony> = {
      ...this.newCeremony,
      event_date: this.newCeremony.event_date || null,
      start_time: this.newCeremony.start_time || null,
    };
    const req$ = this.editingCeremonyId
      ? this.planningService.updateCeremony(this.editingCeremonyId, payload)
      : this.planningService.createCeremony(payload);
    req$.subscribe(() => {
      this.editingCeremonyId = null;
      this.newCeremony = {
        event_type: 'HALDI',
        title: '',
        event_date: '',
        start_time: '10:00',
        venue_name: '',
        guest_estimate: 100,
        budget_allocation: 0,
        schedule_notes: '',
      };
      this.loadAll();
      this.toast.show('Ceremony saved & synced to timeline');
    });
  }

  editCeremony(c: WeddingCeremony) {
    this.editingCeremonyId = c.id ?? null;
    this.newCeremony = { ...c };
  }

  deleteCeremony(c: WeddingCeremony) {
    if (!c.id) return;
    this.planningService.deleteCeremony(c.id).subscribe(() => {
      this.ceremonies = this.ceremonies.filter((x) => x.id !== c.id);
      this.loadAll();
      this.toast.show('Ceremony removed');
    });
  }

  assignVendorToCeremony(c: WeddingCeremony) {
    if (!c.id) return;
    const enqId = this.vendorAssignSelection[c.id];
    if (!enqId) return;
    this.planningService.assignCeremonyVendor(c.id, enqId).subscribe((updated) => {
      const idx = this.ceremonies.findIndex((x) => x.id === c.id);
      if (idx >= 0) this.ceremonies[idx] = updated;
      this.vendorAssignSelection[c.id!] = null;
      this.toast.show('Vendor assigned to ceremony');
    });
  }

  removeVendorFromCeremony(c: WeddingCeremony, enquiryId: number) {
    if (!c.id) return;
    this.planningService.removeCeremonyVendor(c.id, enquiryId).subscribe((updated) => {
      const idx = this.ceremonies.findIndex((x) => x.id === c.id);
      if (idx >= 0) this.ceremonies[idx] = updated;
    });
  }

  tasksCountForCeremony(cId?: number): number {
    if (!cId) return 0;
    return this.allChecklistItems.filter((t) => t.ceremony === cId).length;
  }

  // ==================== VENDORS & ENQUIRIES ====================
  getStageIndex(status: string): number {
    const map: Record<string, number> = {
      PENDING: 0,
      RESPONDED: 1,
      ACCEPTED: 1,
      SCHEDULED: 1,
      QUOTE: 2,
      CONFIRMED: 3,
      COMPLETED: 4,
    };
    return map[status] ?? 0;
  }

  toggleCompareEnquiry(id: number) {
    if (this.compareEnquiryIds.has(id)) this.compareEnquiryIds.delete(id);
    else if (this.compareEnquiryIds.size >= 4) this.toast.show('Compare up to 4 quotes at once', 'warning');
    else this.compareEnquiryIds.add(id);
  }

  get comparedEnquiries(): EnquiryStatus[] {
    return this.inquiries.filter((e) => this.compareEnquiryIds.has(e.id));
  }

  toggleVendorChat(enqId: number) {
    if (this.openChatEnquiryId === enqId) {
      this.openChatEnquiryId = null;
      return;
    }
    this.openChatEnquiryId = enqId;
    this.planningService.getVendorChatHistory(enqId).subscribe((msgs) => {
      this.chatHistoryByEnquiry[enqId] = msgs;
    });
  }

  docsForEnquiry(enqId: number): PlanningDocument[] {
    return this.documents.filter((d) => d.enquiry === enqId);
  }

  reenquire(inq: EnquiryStatus) {
    this.eventService.reenquire(inq.id).subscribe(() => this.toast.show('Vendor reminded'));
  }

  openDepositModal(inq: EnquiryStatus) {
    this.activeEnquiry = inq;
    this.payError = '';
  }

  payDeposit() {
    if (!this.activeEnquiry) return;
    if (this.payMethod === 'UPI' && !/^[\w.\-]{2,}@[a-z]{2,}$/i.test(this.upiId.trim())) {
      this.payError = 'Enter a valid UPI ID, like name@bank.';
      return;
    }
    this.payBusy = true;
    this.eventService.payDeposit(this.activeEnquiry.id, { method: this.payMethod, card_number: this.cardNumber }).subscribe({
      next: () => {
        this.payBusy = false;
        this.activeEnquiry = null;
        this.toast.show('Deposit paid. Booking confirmed & reflected in Budget!');
        this.loadAll();
      },
      error: (err) => {
        this.payBusy = false;
        this.payError = err.error?.error || 'Payment failed.';
      },
    });
  }

  // ==================== DOCUMENTS ====================
  onDocFileSelected(event: any) {
    const file = event.target?.files?.[0];
    this.selectedFile = file || null;
  }

  uploadDocument() {
    if (!this.newDocTitle.trim()) {
      this.toast.show('Enter a document title', 'warning');
      return;
    }
    const fd = new FormData();
    fd.append('title', this.newDocTitle.trim());
    fd.append('doc_type', this.newDocType);
    if (this.newDocEnquiryId) fd.append('enquiry', String(this.newDocEnquiryId));
    if (this.newDocCeremonyId) fd.append('ceremony', String(this.newDocCeremonyId));
    if (this.newDocUrl.trim()) fd.append('external_url', this.newDocUrl.trim());
    if (this.newDocNotes.trim()) fd.append('notes', this.newDocNotes.trim());
    if (this.selectedFile) fd.append('file', this.selectedFile);

    this.planningService.uploadDocument(fd).subscribe(() => {
      this.newDocTitle = '';
      this.newDocUrl = '';
      this.newDocNotes = '';
      this.selectedFile = null;
      this.loadDocuments();
      this.refreshOverviewAndActivity();
      this.toast.show('Document saved securely');
    });
  }

  loadDocuments() {
    this.planningService.getDocuments(this.docFilter).subscribe((d) => (this.documents = d));
  }

  deleteDocument(doc: PlanningDocument) {
    if (!doc.id) return;
    this.planningService.deleteDocument(doc.id).subscribe(() => {
      this.documents = this.documents.filter((d) => d.id !== doc.id);
      this.refreshOverviewAndActivity();
    });
  }

  getFileUrl(url?: string | null): string {
    if (!url) return '';
    return url.startsWith('http') ? url : `${API_BASE}${url}`;
  }

  // ==================== FAMILY COLLABORATION ====================
  saveWorkspaceSettings() {
    if (!this.activeWorkspace) return;
    this.planningService
      .updateWorkspace(this.activeWorkspace.id, {
        couple_names: this.activeWorkspace.couple_names,
        wedding_date: this.activeWorkspace.wedding_date || null,
        wedding_location: this.activeWorkspace.wedding_location,
        notes: this.activeWorkspace.notes,
      })
      .subscribe((u) => {
        this.activeWorkspace = u;
        this.refreshOverviewAndActivity();
        this.toast.show('Wedding workspace updated');
      });
  }

  inviteCollaborator() {
    if (!this.activeWorkspace || !this.inviteIdentifier.trim()) return;
    this.planningService.inviteCollaborator(this.activeWorkspace.id, this.inviteIdentifier.trim(), this.inviteRole).subscribe({
      next: () => {
        this.inviteIdentifier = '';
        this.loadAll();
        this.toast.show('Collaborator added & notified');
      },
      error: (err) => this.toast.show(err.error?.error || 'Could not invite user', 'warning'),
    });
  }

  changeCollaboratorRole(colId: number, role: string) {
    this.planningService.updateCollaboratorRole(colId, role).subscribe(() => {
      this.toast.show('Collaborator permissions updated');
    });
  }

  removeCollaborator(colId: number) {
    if (!this.activeWorkspace) return;
    this.planningService.removeCollaborator(this.activeWorkspace.id, colId).subscribe(() => {
      if (this.activeWorkspace) {
        this.activeWorkspace.collaborators = this.activeWorkspace.collaborators.filter((c) => c.id !== colId);
      }
      this.refreshOverviewAndActivity();
      this.toast.show('Collaborator removed');
    });
  }

  postWsComment() {
    if (!this.newWsComment.trim()) return;
    this.planningService.addComment(this.newWsComment.trim(), 'workspace', 0).subscribe((c) => {
      this.wsComments = [c, ...this.wsComments];
      this.newWsComment = '';
      this.refreshOverviewAndActivity();
    });
  }

  private refreshOverviewAndActivity() {
    this.planningService.getOverview().subscribe((ov) => (this.overview = ov));
    this.planningService.getActivities().subscribe((acts) => (this.activities = acts));
  }
}
