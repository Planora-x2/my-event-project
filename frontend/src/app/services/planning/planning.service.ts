import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { API_BASE } from '../../constants';

const unwrap = <T>(res: any): T[] => (Array.isArray(res) ? res : (res?.results ?? []));

export interface SubtaskItem {
  id: string;
  title: string;
  is_completed: boolean;
}

export interface ChecklistItem {
  id?: number;
  title: string;
  description?: string;
  due_date?: string | null;
  priority?: 'HIGH' | 'MEDIUM' | 'LOW';
  assignee_name?: string;
  subtasks?: SubtaskItem[];
  sort_order?: number;
  ceremony?: number | null;
  ceremony_title?: string;
  category?: string;
  checklist_title?: string;
  is_completed: boolean;
  checklist?: number;
}

export interface PlanningChecklist {
  id?: number;
  title: string;
  category?: string;
  ceremony?: number | null;
  ceremony_title?: string;
  is_default?: boolean;
  items?: ChecklistItem[];
}

export interface TimelineMilestone {
  id?: number;
  title: string;
  description?: string;
  category?: string;
  ceremony?: number | null;
  ceremony_title?: string;
  due_date: string | null;
  reminder_days_before?: number;
  is_completed: boolean;
}

export interface WeddingCeremony {
  id?: number;
  event_type: string;
  title: string;
  event_date: string | null;
  start_time?: string | null;
  venue_name?: string;
  venue_address?: string;
  guest_estimate: number;
  budget_allocation: number;
  schedule_notes?: string;
  assigned_vendors?: any[];
}

export interface PlanningDocument {
  id?: number;
  title: string;
  doc_type: string;
  enquiry?: number | null;
  enquiry_title?: string;
  ceremony?: number | null;
  ceremony_title?: string;
  file?: string | null;
  external_url?: string;
  notes?: string;
  uploaded_at?: string;
}

export interface Collaborator {
  id: number;
  user: number;
  username: string;
  email: string;
  role: string;
  status: string;
}

export interface EventGroup {
  id: number;
  name: string;
  couple_names: string;
  wedding_date: string | null;
  wedding_location: string;
  notes: string;
  owner_name: string;
  collaborators: Collaborator[];
}

export interface PlanningComment {
  id?: number;
  author_name?: string;
  target_type: string;
  target_id: number;
  body: string;
  created_at?: string;
}

export interface PlanningActivity {
  id: number;
  actor_name: string;
  action: string;
  entity_type: string;
  created_at: string;
}

export interface Collection {
  id?: number;
  title: string;
  palette?: string[];
  notes?: string;
  items?: any[];
}

export interface EnquiryStatus {
  id: number;
  event: number;
  event_details?: any;
  status: string;
  package_tier?: string;
  quote_amount?: number;
  quote_notes?: string;
  quote_contract_terms?: string;
  quote_valid_until?: string;
  deposit_amount?: number;
  is_paid_full?: boolean;
  is_cancelled?: boolean;
  cancelled_by?: string;
  cancel_reason?: string;
  refund_amount?: number;
  event_date?: string;
  reschedule_date?: string;
  reschedule_by?: string;
  reschedule_status?: string;
  created_at: string;
  updated_at: string;
}

@Injectable({
  providedIn: 'root'
})
export class PlanningService {
  private apiUrl = `${API_BASE}/api/planning`;

  constructor(private http: HttpClient) {}

  getOverview(): Observable<any> {
    return this.http.get<any>(`${this.apiUrl}/overview/`);
  }

  getChecklists(): Observable<PlanningChecklist[]> {
    return this.http.get<any>(`${this.apiUrl}/checklists/`).pipe(map(res => unwrap<PlanningChecklist>(res)));
  }

  createChecklist(data: any): Observable<PlanningChecklist> {
    return this.http.post<PlanningChecklist>(`${this.apiUrl}/checklists/`, data);
  }

  deleteChecklist(id: number): Observable<any> {
    return this.http.delete(`${this.apiUrl}/checklists/${id}/`);
  }

  seedDefaultChecklists(): Observable<any> {
    return this.http.post(`${this.apiUrl}/checklists/seed_defaults/`, {});
  }

  addChecklistItem(checklistId: number, data: any): Observable<ChecklistItem> {
    return this.http.post<ChecklistItem>(`${this.apiUrl}/checklists/${checklistId}/add_item/`, data);
  }

  updateChecklistItem(id: number, data: any): Observable<ChecklistItem> {
    return this.http.patch<ChecklistItem>(`${this.apiUrl}/checklist-items/${id}/`, data);
  }

  deleteChecklistItem(id: number): Observable<any> {
    return this.http.delete(`${this.apiUrl}/checklist-items/${id}/`);
  }

  bulkChecklistAction(ids: number[], action: string, extra: any = {}): Observable<any> {
    return this.http.post(`${this.apiUrl}/checklist-items/bulk_action/`, { ids, action, ...extra });
  }

  reorderChecklistItems(orderedIds: number[]): Observable<any> {
    return this.http.post(`${this.apiUrl}/checklist-items/reorder/`, { ordered_ids: orderedIds });
  }

  getMilestones(): Observable<TimelineMilestone[]> {
    return this.http.get<any>(`${this.apiUrl}/timeline-milestones/`).pipe(map(res => unwrap<TimelineMilestone>(res)));
  }

  createMilestone(data: any): Observable<TimelineMilestone> {
    return this.http.post<TimelineMilestone>(`${this.apiUrl}/timeline-milestones/`, data);
  }

  updateMilestone(id: number, data: any): Observable<TimelineMilestone> {
    return this.http.patch<TimelineMilestone>(`${this.apiUrl}/timeline-milestones/${id}/`, data);
  }

  deleteMilestone(id: number): Observable<any> {
    return this.http.delete(`${this.apiUrl}/timeline-milestones/${id}/`);
  }

  generateTimelineFromDate(weddingDate: string): Observable<TimelineMilestone[]> {
    return this.http.post<TimelineMilestone[]>(`${this.apiUrl}/timeline-milestones/generate_from_date/`, { wedding_date: weddingDate });
  }

  getCeremonies(): Observable<WeddingCeremony[]> {
    return this.http.get<any>(`${this.apiUrl}/ceremonies/`).pipe(map(res => unwrap<WeddingCeremony>(res)));
  }

  createCeremony(data: Partial<WeddingCeremony>): Observable<WeddingCeremony> {
    return this.http.post<WeddingCeremony>(`${this.apiUrl}/ceremonies/`, data);
  }

  updateCeremony(id: number, data: Partial<WeddingCeremony>): Observable<WeddingCeremony> {
    return this.http.patch<WeddingCeremony>(`${this.apiUrl}/ceremonies/${id}/`, data);
  }

  deleteCeremony(id: number): Observable<any> {
    return this.http.delete(`${this.apiUrl}/ceremonies/${id}/`);
  }

  assignCeremonyVendor(ceremonyId: number, enquiryId: number): Observable<WeddingCeremony> {
    return this.http.post<WeddingCeremony>(`${this.apiUrl}/ceremonies/${ceremonyId}/assign_vendor/`, { enquiry_id: enquiryId });
  }

  removeCeremonyVendor(ceremonyId: number, enquiryId: number): Observable<WeddingCeremony> {
    return this.http.post<WeddingCeremony>(`${this.apiUrl}/ceremonies/${ceremonyId}/remove_vendor/`, { enquiry_id: enquiryId });
  }

  getDocuments(docType?: string): Observable<PlanningDocument[]> {
    let params = new HttpParams();
    if (docType && docType !== 'ALL') params = params.set('doc_type', docType);
    return this.http.get<any>(`${this.apiUrl}/documents/`, { params }).pipe(map(res => unwrap<PlanningDocument>(res)));
  }

  uploadDocument(formData: FormData): Observable<PlanningDocument> {
    return this.http.post<PlanningDocument>(`${this.apiUrl}/documents/`, formData);
  }

  deleteDocument(id: number): Observable<any> {
    return this.http.delete(`${this.apiUrl}/documents/${id}/`);
  }

  getWorkspaces(): Observable<EventGroup[]> {
    return this.http.get<any>(`${this.apiUrl}/groups/`).pipe(map(res => unwrap<EventGroup>(res)));
  }

  updateWorkspace(id: number, data: Partial<EventGroup>): Observable<EventGroup> {
    return this.http.patch<EventGroup>(`${this.apiUrl}/groups/${id}/`, data);
  }

  inviteCollaborator(groupId: number, identifier: string, role: string): Observable<Collaborator> {
    return this.http.post<Collaborator>(`${this.apiUrl}/groups/${groupId}/invite/`, { identifier, role });
  }

  updateCollaboratorRole(id: number, role: string): Observable<Collaborator> {
    return this.http.patch<Collaborator>(`${this.apiUrl}/collaborators/${id}/`, { role });
  }

  removeCollaborator(groupId: number, collaboratorId: number): Observable<any> {
    return this.http.post(`${this.apiUrl}/groups/${groupId}/remove_collaborator/`, { collaborator_id: collaboratorId });
  }

  getComments(targetType = 'workspace', targetId = 0): Observable<PlanningComment[]> {
    const params = new HttpParams().set('target_type', targetType).set('target_id', String(targetId));
    return this.http.get<any>(`${this.apiUrl}/comments/`, { params }).pipe(map(res => unwrap<PlanningComment>(res)));
  }

  addComment(body: string, targetType = 'workspace', targetId = 0): Observable<PlanningComment> {
    return this.http.post<PlanningComment>(`${this.apiUrl}/comments/`, { body, target_type: targetType, target_id: targetId });
  }

  getActivities(): Observable<PlanningActivity[]> {
    return this.http.get<any>(`${this.apiUrl}/activities/`).pipe(map(res => unwrap<PlanningActivity>(res)));
  }

  getCollections(): Observable<Collection[]> {
    return this.http.get<any>(`${this.apiUrl}/collections/`).pipe(map(res => unwrap<Collection>(res)));
  }

  createCollection(data: any): Observable<Collection> {
    return this.http.post<Collection>(`${this.apiUrl}/collections/`, data);
  }

  updateCollection(id: number, data: Partial<Collection>): Observable<Collection> {
    return this.http.patch<Collection>(`${this.apiUrl}/collections/${id}/`, data);
  }

  addToCollection(collectionId: number, eventId: number): Observable<any> {
    return this.http.post(`${this.apiUrl}/collections/${collectionId}/add_item/`, { event: eventId });
  }

  removeFromCollection(collectionId: number, eventId: number): Observable<any> {
    return this.http.post(`${this.apiUrl}/collections/${collectionId}/remove_item/`, { event: eventId });
  }

  getBudgets(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/budgets/`).pipe(map(res => unwrap<any>(res)));
  }

  updateBudget(id: number, plannedAmount: number): Observable<any> {
    return this.http.patch<any>(`${this.apiUrl}/budgets/${id}/`, { planned_amount: plannedAmount });
  }

  getSeatingTables(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/seating-tables/`).pipe(map(res => unwrap<any>(res)));
  }

  addSeatingTable(capacity: number = 8): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/seating-tables/`, { capacity });
  }

  assignSeat(tableId: number, guestName: string, seatsNeeded: number): Observable<any[]> {
    return this.http.post<any[]>(`${this.apiUrl}/seating-tables/${tableId}/assign/`, {
      guest_name: guestName,
      seats_needed: seatsNeeded
    });
  }

  unassignSeat(guestName: string): Observable<any[]> {
    return this.http.post<any[]>(`${this.apiUrl}/seating-tables/unassign/`, { guest_name: guestName });
  }

  clearSeating(): Observable<any[]> {
    return this.http.post<any[]>(`${this.apiUrl}/seating-tables/clear_all/`, {});
  }

  autoAssignSeats(): Observable<any[]> {
    return this.http.post<any[]>(`${this.apiUrl}/seating-tables/auto_assign/`, {});
  }

  getInquiries(): Observable<EnquiryStatus[]> {
    return this.http.get<any>(`${API_BASE}/api/events/enquiries/`).pipe(map(res => unwrap<EnquiryStatus>(res)));
  }

  getVendorChatHistory(enquiryId: number): Observable<any[]> {
    return this.http.get<any>(`${API_BASE}/api/interactions/messages/?room=enq_${enquiryId}`).pipe(map(res => unwrap<any>(res)));
  }
}
