import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { API_BASE, WS_BASE } from '../../constants';

const unwrap = <T>(res: any): T[] => (Array.isArray(res) ? res : (res?.results ?? []));

@Injectable({
  providedIn: 'root'
})
export class InteractionService {
  private apiUrl = `${API_BASE}/api/interactions`;
  private wsUrl = `${WS_BASE}/ws/chat`;
  private socket: WebSocket | null = null;

  constructor(private http: HttpClient) {}

  getComments(eventId: number): Observable<any[]> {
    const params = new HttpParams().set('event', eventId.toString());
    return this.http.get<any>(`${this.apiUrl}/comments/`, { params }).pipe(map(res => unwrap<any>(res)));
  }

  postComment(eventId: number, text: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/comments/`, { event: eventId, text });
  }

  replyToComment(commentId: number, vendorReply: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/comments/${commentId}/reply/`, { vendor_reply: vendorReply });
  }

  getMessages(roomName?: string): Observable<any[]> {
    let params = new HttpParams();
    if (roomName) params = params.set('room', roomName);
    return this.http.get<any>(`${this.apiUrl}/messages/`, { params }).pipe(map(res => unwrap<any>(res)));
  }

  sendMessage(roomName: string, message: string, receiverId?: number, channel: string = 'In-app'): Observable<any> {
    const payload: any = {
      room_group_name: roomName,
      message,
      channel
    };
    if (receiverId) payload.receiver = receiverId;
    return this.http.post<any>(`${this.apiUrl}/messages/`, payload);
  }

  markMessagesRead(roomName: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/messages/mark_read/`, { room: roomName });
  }

  sendToAI(message: string, sessionId?: number | null): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/ai_chat/`, { message, session_id: sessionId || null });
  }

  getAIHistory(): Observable<any> {
    return this.http.get<any>(`${this.apiUrl}/ai_chat/`);
  }

  resetAISession(): Observable<any> {
    return this.http.delete<any>(`${this.apiUrl}/ai_chat/`);
  }

  getAIConfig(): Observable<any> {
    return this.http.get<any>(`${this.apiUrl}/ai_config/`);
  }

  updateAIConfig(payload: any): Observable<any> {
    return this.http.patch<any>(`${this.apiUrl}/ai_config/`, payload);
  }

  connectToChat(roomName: string, onMessageCallback: (msg: any) => void) {
    if (this.socket) {
      this.socket.close();
    }
    this.socket = new WebSocket(`${this.wsUrl}/${roomName}/`);
    this.socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      onMessageCallback(data);
    };
  }

  disconnectChat() {
    if (this.socket) {
      this.socket.close();
      this.socket = null;
    }
  }
}
