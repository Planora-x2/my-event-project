from datetime import datetime
from dateutil.relativedelta import relativedelta
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    PlanningChecklist, ChecklistItem, TimelineMilestone, WeddingCeremony,
    PlanningDocument, PlanningComment, PlanningActivity,
    Collection, CollectionItem, EventGroup, Collaborator,
    BudgetCategory, SeatingTable, SeatingAssignment
)
from .serializers import (
    PlanningChecklistSerializer, ChecklistItemSerializer, TimelineMilestoneSerializer,
    WeddingCeremonySerializer, PlanningDocumentSerializer, PlanningCommentSerializer,
    PlanningActivitySerializer, CollectionSerializer, CollectionItemSerializer,
    EventGroupSerializer, CollaboratorSerializer, BudgetCategorySerializer,
    SeatingTableSerializer
)
from events.models import Enquiry, RSVP, WeddingCard, Booking
from interactions.models import Notification, SavedEvent

User = get_user_model()

EDIT_ROLES = {
    Collaborator.Role.OWNER,
    Collaborator.Role.CO_PLANNER,
    Collaborator.Role.PLANNER,
    Collaborator.Role.FAMILY,
}
ADMIN_WORKSPACE_ROLES = {
    Collaborator.Role.OWNER,
    Collaborator.Role.CO_PLANNER,
}


def _get_or_create_workspace(user):
    """Return user's active wedding workspace (owned or accepted collaborator)."""
    ws = EventGroup.objects.filter(
        Q(created_by=user) | Q(collaborators__user=user, collaborators__status='ACCEPTED')
    ).order_by('id').first()
    if ws:
        return ws
    return EventGroup.objects.create(
        created_by=user,
        name=f"{user.username}'s Wedding Workspace",
        couple_names=user.get_full_name() or user.username,
    )


def _accessible_owner_ids(user):
    """Return workspace owner user IDs this user is authorized to access."""
    groups = EventGroup.objects.filter(
        Q(created_by=user) | Q(collaborators__user=user, collaborators__status='ACCEPTED')
    ).values_list('created_by_id', flat=True)
    ids = set(groups)
    ids.add(user.id)
    return list(ids)


def _user_role_in_group(user, group):
    if group.created_by_id == user.id:
        return Collaborator.Role.OWNER
    col = group.collaborators.filter(user=user, status='ACCEPTED').first()
    return col.role if col else None


def _require_write_access(user, owner_id=None):
    """Enforce read-only VIEWER restrictions and prevent unauthorized workspace access."""
    ws = EventGroup.objects.filter(created_by_id=owner_id).first() if owner_id else _get_or_create_workspace(user)
    if ws is None:
        return _get_or_create_workspace(user)
    role = _user_role_in_group(user, ws)
    if not role:
        raise PermissionDenied('You do not have access to this wedding workspace.')
    if role == Collaborator.Role.VIEWER:
        raise PermissionDenied('View-only collaborators cannot modify this workspace.')
    return ws


def _log_activity(user, action_text, entity_type='workspace', entity_id=None, owner_id=None):
    ws = EventGroup.objects.filter(created_by_id=owner_id).first() if owner_id else _get_or_create_workspace(user)
    if ws:
        PlanningActivity.objects.create(
            group=ws,
            actor=user,
            action=action_text[:255],
            entity_type=entity_type,
            entity_id=entity_id,
        )


STARTER_CHECKLISTS = [
    ('Venue & Logistics', 'Venue', ['Shortlist 3 reception venues', 'Confirm ceremony pavilion & backup plan', 'Finalize floor plan & guest flow'], 'HIGH'),
    ('Photography & Film', 'Photography', ['Book wedding photographer & videographer', 'Schedule pre-wedding shoot', 'Share shot list & family portrait names'], 'HIGH'),
    ('Bridal & Groom Attire', 'Attire & Jewellery', ['Finalize wedding sarees / sherwani', 'Book bridal hair & makeup trial', 'Arrange jewellery & accessories'], 'MEDIUM'),
    ('Catering & Hospitality', 'Catering', ['Select ceremony & reception menu tasting', 'Confirm dietary options for elders & guests', 'Arrange airport & hotel transfers'], 'MEDIUM'),
    ('Invitations & RSVPs', 'Invitations', ['Design digital wedding card & QR passes', 'Collect family address & WhatsApp list', 'Follow up on pending RSVPs'], 'HIGH'),
    ('Ceremonies & Rituals', 'Rituals', ['Confirm priest / officiant & muhurtham', 'Prepare Haldi, Mehndi & Puja samagri', 'Coordinate Sangeet performances & music'], 'MEDIUM'),
]


class PlanningChecklistViewSet(viewsets.ModelViewSet):
    serializer_class = PlanningChecklistSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PlanningChecklist.objects.filter(
            user_id__in=_accessible_owner_ids(self.request.user)
        ).prefetch_related('items', 'items__ceremony', 'items__checklist')

    def perform_create(self, serializer):
        ws = _require_write_access(self.request.user)
        cl = serializer.save(user=ws.created_by)
        _log_activity(self.request.user, f'Created checklist "{cl.title}"', 'checklist', cl.id, ws.created_by_id)

    @action(detail=True, methods=['post'])
    def add_item(self, request, pk=None):
        checklist = self.get_object()
        _require_write_access(request.user, checklist.user_id)
        serializer = ChecklistItemSerializer(data=request.data)
        if serializer.is_valid():
            order = checklist.items.count() + 1
            item = serializer.save(checklist=checklist, sort_order=order)
            _log_activity(request.user, f'Added task "{item.title}"', 'checklist_item', item.id, checklist.user_id)
            return Response(ChecklistItemSerializer(item).data, status=201)
        return Response(serializer.errors, status=400)

    @action(detail=False, methods=['post'])
    def seed_defaults(self, request):
        ws = _require_write_access(request.user)
        owner = ws.created_by
        created = 0
        for title, cat, tasks, prio in STARTER_CHECKLISTS:
            cl, cl_created = PlanningChecklist.objects.get_or_create(
                user=owner, title=title,
                defaults={'category': cat, 'is_default': True}
            )
            if cl_created:
                created += 1
            existing_titles = set(cl.items.values_list('title', flat=True))
            for idx, task_title in enumerate(tasks, start=1):
                if task_title not in existing_titles:
                    ChecklistItem.objects.create(
                        checklist=cl, title=task_title, priority=prio, sort_order=idx
                    )
        _log_activity(request.user, 'Applied starter wedding checklist categories', 'checklist', None, owner.id)
        qs = self.get_queryset()
        return Response({'created_categories': created, 'checklists': PlanningChecklistSerializer(qs, many=True).data})


class ChecklistItemViewSet(viewsets.ModelViewSet):
    serializer_class = ChecklistItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = ChecklistItem.objects.filter(
            checklist__user_id__in=_accessible_owner_ids(self.request.user)
        ).select_related('checklist', 'ceremony')
        params = self.request.query_params
        status_f = params.get('status')
        if status_f == 'completed':
            qs = qs.filter(is_completed=True)
        elif status_f == 'pending':
            qs = qs.filter(is_completed=False)
        elif status_f == 'overdue':
            qs = qs.filter(is_completed=False, due_date__lt=timezone.localdate())
        if params.get('priority'):
            qs = qs.filter(priority=params['priority'].upper())
        if params.get('category'):
            qs = qs.filter(checklist__category__iexact=params['category'])
        if params.get('assignee'):
            qs = qs.filter(assignee_name__icontains=params['assignee'])
        if params.get('ceremony'):
            qs = qs.filter(ceremony_id=params['ceremony'])
        if params.get('q'):
            q = params['q'].strip()
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(assignee_name__icontains=q))
        return qs

    def perform_update(self, serializer):
        inst = self.get_object()
        _require_write_access(self.request.user, inst.checklist.user_id)
        was_done = inst.is_completed
        completed_val = serializer.validated_data.get('is_completed', was_done)
        extra = {}
        if completed_val and not was_done:
            extra['completed_at'] = timezone.now()
        elif not completed_val and was_done:
            extra['completed_at'] = None
        updated = serializer.save(**extra)
        verb = 'Completed' if updated.is_completed and not was_done else 'Updated'
        _log_activity(self.request.user, f'{verb} task "{updated.title}"', 'checklist_item', updated.id, inst.checklist.user_id)

    def perform_destroy(self, instance):
        _require_write_access(self.request.user, instance.checklist.user_id)
        owner_id = instance.checklist.user_id
        title = instance.title
        instance.delete()
        _log_activity(self.request.user, f'Removed task "{title}"', 'checklist_item', None, owner_id)

    @action(detail=False, methods=['post'])
    def bulk_action(self, request):
        ids = request.data.get('ids') or []
        act = request.data.get('action')
        items = self.get_queryset().filter(id__in=ids)
        if not items.exists():
            return Response({'updated': 0})
        _require_write_access(request.user, items.first().checklist.user_id)
        if act == 'complete':
            count = items.update(is_completed=True, completed_at=timezone.now())
            _log_activity(request.user, f'Marked {count} task(s) complete', 'checklist_item')
        elif act == 'reopen':
            count = items.update(is_completed=False, completed_at=None)
        elif act == 'delete':
            count = items.count()
            items.delete()
        elif act == 'priority':
            prio = (request.data.get('priority') or 'MEDIUM').upper()
            count = items.update(priority=prio)
        elif act == 'assign':
            assignee = (request.data.get('assignee_name') or '').strip()
            count = items.update(assignee_name=assignee)
        else:
            return Response({'error': 'Unsupported bulk action.'}, status=400)
        return Response({'updated': count})

    @action(detail=False, methods=['post'])
    def reorder(self, request):
        ordered_ids = request.data.get('ordered_ids') or []
        owned = set(self.get_queryset().filter(id__in=ordered_ids).values_list('id', flat=True))
        with transaction.atomic():
            for idx, item_id in enumerate(ordered_ids, start=1):
                if item_id in owned:
                    ChecklistItem.objects.filter(id=item_id).update(sort_order=idx)
        return Response({'reordered': len(owned)})


class TimelineMilestoneViewSet(viewsets.ModelViewSet):
    serializer_class = TimelineMilestoneSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = TimelineMilestone.objects.filter(
            user_id__in=_accessible_owner_ids(self.request.user)
        ).select_related('ceremony').order_by('due_date', 'id')
        ceremony_id = self.request.query_params.get('ceremony')
        if ceremony_id:
            qs = qs.filter(ceremony_id=ceremony_id)
        return qs

    def perform_create(self, serializer):
        ws = _require_write_access(self.request.user)
        m = serializer.save(user=ws.created_by)
        _log_activity(self.request.user, f'Added milestone "{m.title}"', 'milestone', m.id, ws.created_by_id)

    def perform_update(self, serializer):
        inst = self.get_object()
        _require_write_access(self.request.user, inst.user_id)
        m = serializer.save()
        _log_activity(self.request.user, f'Updated milestone "{m.title}"', 'milestone', m.id, inst.user_id)

    @action(detail=False, methods=['post'])
    def generate_from_date(self, request):
        ws = _require_write_access(request.user)
        owner = ws.created_by
        date_str = request.data.get('wedding_date')
        if not date_str:
            return Response({'error': 'wedding_date is required.'}, status=400)
        try:
            wedding_dt = datetime.strptime(date_str[:10], '%Y-%m-%d').date()
        except ValueError:
            return Response({'error': 'Invalid wedding_date format (YYYY-MM-DD).'}, status=400)

        ws.wedding_date = wedding_dt
        ws.save(update_fields=['wedding_date'])

        templates = [
            ('Book venue & lock dates', 10, 'Venue'),
            ('Book photography & film team', 8, 'Photography'),
            ('Confirm catering & menu tasting', 6, 'Catering'),
            ('Finalize outfits & bridal styling', 5, 'Attire'),
            ('Send wedding cards & open RSVPs', 3, 'Invitations'),
            ('Finalize seating chart & vendor run-sheet', 1, 'Logistics'),
            ('Wedding Day Celebration', 0, 'Ceremony'),
        ]
        for title, months, cat in templates:
            if not TimelineMilestone.objects.filter(user=owner, title=title).exists():
                TimelineMilestone.objects.create(
                    user=owner,
                    title=title,
                    category=cat,
                    due_date=wedding_dt - relativedelta(months=months),
                )
        # Also sync any WeddingCeremony dates without milestones
        for c in WeddingCeremony.objects.filter(user=owner, event_date__isnull=False):
            TimelineMilestone.objects.update_or_create(
                user=owner, ceremony=c,
                defaults={'title': f'{c.title} ({c.get_event_type_display()})', 'due_date': c.event_date, 'category': 'Ceremony'}
            )
        _log_activity(request.user, f'Generated wedding timeline for {wedding_dt}', 'timeline', None, owner.id)
        return Response(TimelineMilestoneSerializer(self.get_queryset(), many=True).data)


class WeddingCeremonyViewSet(viewsets.ModelViewSet):
    serializer_class = WeddingCeremonySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return WeddingCeremony.objects.filter(
            user_id__in=_accessible_owner_ids(self.request.user)
        ).prefetch_related('assigned_enquiries__event')

    def _sync_timeline(self, ceremony):
        if ceremony.event_date:
            TimelineMilestone.objects.update_or_create(
                user=ceremony.user,
                ceremony=ceremony,
                defaults={
                    'title': ceremony.title,
                    'category': 'Ceremony',
                    'due_date': ceremony.event_date,
                    'description': ceremony.venue_name or ceremony.schedule_notes,
                }
            )

    def perform_create(self, serializer):
        ws = _require_write_access(self.request.user)
        c = serializer.save(user=ws.created_by, group=ws)
        self._sync_timeline(c)
        _log_activity(self.request.user, f'Created ceremony "{c.title}"', 'ceremony', c.id, ws.created_by_id)

    def perform_update(self, serializer):
        inst = self.get_object()
        _require_write_access(self.request.user, inst.user_id)
        c = serializer.save()
        self._sync_timeline(c)
        _log_activity(self.request.user, f'Updated ceremony "{c.title}"', 'ceremony', c.id, inst.user_id)

    @action(detail=True, methods=['post'])
    def assign_vendor(self, request, pk=None):
        ceremony = self.get_object()
        _require_write_access(request.user, ceremony.user_id)
        enq_id = request.data.get('enquiry_id')
        enq = Enquiry.objects.filter(id=enq_id, user_id__in=_accessible_owner_ids(request.user)).first()
        if not enq:
            return Response({'error': 'Enquiry not found in your workspace.'}, status=404)
        ceremony.assigned_enquiries.add(enq)
        _log_activity(request.user, f'Assigned {enq.event.title} to {ceremony.title}', 'ceremony', ceremony.id, ceremony.user_id)
        return Response(WeddingCeremonySerializer(ceremony).data)

    @action(detail=True, methods=['post'])
    def remove_vendor(self, request, pk=None):
        ceremony = self.get_object()
        _require_write_access(request.user, ceremony.user_id)
        ceremony.assigned_enquiries.remove(request.data.get('enquiry_id'))
        return Response(WeddingCeremonySerializer(ceremony).data)


class PlanningDocumentViewSet(viewsets.ModelViewSet):
    serializer_class = PlanningDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = PlanningDocument.objects.filter(
            user_id__in=_accessible_owner_ids(self.request.user)
        ).select_related('enquiry__event', 'ceremony')
        doc_type = self.request.query_params.get('doc_type')
        if doc_type and doc_type != 'ALL':
            qs = qs.filter(doc_type=doc_type)
        enquiry_id = self.request.query_params.get('enquiry')
        if enquiry_id:
            qs = qs.filter(enquiry_id=enquiry_id)
        return qs

    def perform_create(self, serializer):
        ws = _require_write_access(self.request.user)
        doc = serializer.save(user=ws.created_by, group=ws)
        _log_activity(self.request.user, f'Uploaded document "{doc.title}"', 'document', doc.id, ws.created_by_id)

    def perform_destroy(self, instance):
        _require_write_access(self.request.user, instance.user_id)
        title = instance.title
        owner_id = instance.user_id
        instance.delete()
        _log_activity(self.request.user, f'Deleted document "{title}"', 'document', None, owner_id)


class EventGroupViewSet(viewsets.ModelViewSet):
    serializer_class = EventGroupSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return EventGroup.objects.filter(
            Q(created_by=self.request.user) | Q(collaborators__user=self.request.user)
        ).prefetch_related('collaborators__user').distinct()

    def list(self, request, *args, **kwargs):
        if not self.get_queryset().exists():
            _get_or_create_workspace(request.user)
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        group = self.get_object()
        role = _user_role_in_group(self.request.user, group)
        if role not in ADMIN_WORKSPACE_ROLES:
            raise PermissionDenied('Only Owners and Co-Planners can edit workspace details.')
        ws = serializer.save()
        _log_activity(self.request.user, 'Updated wedding workspace settings', 'workspace', ws.id, ws.created_by_id)

    @action(detail=True, methods=['post'])
    def invite(self, request, pk=None):
        group = self.get_object()
        role = _user_role_in_group(request.user, group)
        if role not in ADMIN_WORKSPACE_ROLES:
            raise PermissionDenied('Only Owners and Co-Planners can invite collaborators.')
        identifier = (request.data.get('identifier') or '').strip()
        target_role = (request.data.get('role') or Collaborator.Role.FAMILY).upper()
        if not identifier:
            return Response({'error': 'Username or email is required.'}, status=400)
        target_user = User.objects.filter(Q(username__iexact=identifier) | Q(email__iexact=identifier)).first()
        if not target_user:
            return Response({'error': f'No registered user found for "{identifier}".'}, status=404)
        if target_user.id == group.created_by_id:
            return Response({'error': 'Workspace owner is already in the workspace.'}, status=400)

        col, created = Collaborator.objects.update_or_create(
            group=group,
            user=target_user,
            defaults={
                'role': target_role if target_role in Collaborator.Role.values else Collaborator.Role.FAMILY,
                'status': Collaborator.InviteStatus.ACCEPTED,
                'invited_email': target_user.email or '',
            }
        )
        Notification.objects.create(
            recipient=target_user,
            message=f"{request.user.username} added you as {col.get_role_display()} to {group.couple_names or group.name}."
        )
        _log_activity(request.user, f'Added collaborator {target_user.username} ({col.get_role_display()})', 'collaborator', col.id, group.created_by_id)
        return Response(CollaboratorSerializer(col).data, status=201 if created else 200)

    @action(detail=True, methods=['post'])
    def add_collaborator(self, request, pk=None):
        group = self.get_object()
        role = _user_role_in_group(self.request.user, group)
        if role not in ADMIN_WORKSPACE_ROLES:
            raise PermissionDenied('Only Owners and Co-Planners can add collaborators.')
        serializer = CollaboratorSerializer(data=request.data)
        if serializer.is_valid():
            col = serializer.save(group=group)
            return Response(CollaboratorSerializer(col).data, status=201)
        return Response(serializer.errors, status=400)

    @action(detail=True, methods=['post'])
    def remove_collaborator(self, request, pk=None):
        group = self.get_object()
        role = _user_role_in_group(self.request.user, group)
        if role not in ADMIN_WORKSPACE_ROLES:
            raise PermissionDenied('Only Owners and Co-Planners can remove collaborators.')
        col_id = request.data.get('collaborator_id')
        Collaborator.objects.filter(group=group, id=col_id).delete()
        _log_activity(request.user, 'Removed a workspace collaborator', 'collaborator', None, group.created_by_id)
        return Response({'removed': True})


class CollaboratorViewSet(viewsets.ModelViewSet):
    serializer_class = CollaboratorSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Collaborator.objects.filter(
            Q(group__created_by=self.request.user) | Q(user=self.request.user)
        ).select_related('user', 'group')

    def perform_update(self, serializer):
        col = self.get_object()
        if _user_role_in_group(self.request.user, col.group) not in ADMIN_WORKSPACE_ROLES:
            raise PermissionDenied('Only Owners and Co-Planners can change collaborator roles.')
        serializer.save()


class PlanningCommentViewSet(viewsets.ModelViewSet):
    serializer_class = PlanningCommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        group_ids = EventGroup.objects.filter(
            Q(created_by=self.request.user) | Q(collaborators__user=self.request.user, collaborators__status='ACCEPTED')
        ).values_list('id', flat=True)
        qs = PlanningComment.objects.filter(group_id__in=group_ids).select_related('author')
        target_type = self.request.query_params.get('target_type')
        if target_type:
            qs = qs.filter(target_type=target_type)
        target_id = self.request.query_params.get('target_id')
        if target_id:
            qs = qs.filter(target_id=target_id)
        return qs

    def perform_create(self, serializer):
        ws = _require_write_access(self.request.user)
        c = serializer.save(group=ws, author=self.request.user)
        _log_activity(self.request.user, f'Commented on {c.target_type}', 'comment', c.id, ws.created_by_id)


class PlanningActivityViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PlanningActivitySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        group_ids = EventGroup.objects.filter(
            Q(created_by=self.request.user) | Q(collaborators__user=self.request.user, collaborators__status='ACCEPTED')
        ).values_list('id', flat=True)
        return PlanningActivity.objects.filter(group_id__in=group_ids).select_related('actor')[:50]


class PlanningOverviewView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        ws = _get_or_create_workspace(request.user)
        owner_ids = _accessible_owner_ids(request.user)
        today = timezone.localdate()

        # Primary wedding card supplies couple names / wedding date if workspace lacks them
        card = WeddingCard.objects.filter(user_id__in=owner_ids).select_related('venue').order_by('-updated_at').first()
        couple_names = ws.couple_names or (f"{card.bride_name} & {card.groom_name}" if card else request.user.username)
        wedding_date = ws.wedding_date or (card.date.date() if card and card.date else None)
        wedding_location = ws.wedding_location or (
            card.venue.name if card and card.venue else (card.custom_venue_address or card.custom_venue_name or '') if card else ''
        )
        countdown_days = (wedding_date - today).days if wedding_date else None

        tasks = ChecklistItem.objects.filter(checklist__user_id__in=owner_ids)
        total_tasks = tasks.count()
        completed_tasks = tasks.filter(is_completed=True).count()
        remaining_tasks = total_tasks - completed_tasks
        completion_pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0
        overdue_tasks = tasks.filter(is_completed=False, due_date__lt=today).count()

        priorities = list(
            tasks.filter(is_completed=False)
            .order_by('due_date', '-priority', 'sort_order')
            .values('id', 'title', 'due_date', 'priority', 'assignee_name')[:6]
        )

        milestones = TimelineMilestone.objects.filter(user_id__in=owner_ids)
        upcoming_deadlines = list(
            milestones.filter(is_completed=False, due_date__isnull=False)
            .order_by('due_date')
            .values('id', 'title', 'due_date', 'category')[:5]
        )
        overdue_milestones = milestones.filter(is_completed=False, due_date__lt=today).count()

        enquiries = Enquiry.objects.filter(user_id__in=owner_ids)
        confirmed_qs = enquiries.filter(is_cancelled=False, status__in=[Enquiry.Status.CONFIRMED, Enquiry.Status.COMPLETED])
        committed_agg = confirmed_qs.aggregate(total_quote=Sum('quote_amount'), total_deposit=Sum('deposit_amount'))
        planned_agg = BudgetCategory.objects.filter(user_id__in=owner_ids).aggregate(total=Sum('planned_amount'))

        # Paid full enquiries count whole quote_amount as paid
        paid_total = 0.0
        for row in confirmed_qs.values('quote_amount', 'deposit_amount', 'is_paid_full'):
            paid_total += float(row['quote_amount'] or 0) if row['is_paid_full'] else float(row['deposit_amount'] or 0)

        rsvps = RSVP.objects.filter(wedding_card__user_id__in=owner_ids)
        attending_guests = rsvps.filter(is_attending=True).aggregate(c=Sum('guest_count'))['c'] or 0
        seated_guests = SeatingAssignment.objects.filter(user_id__in=owner_ids).aggregate(c=Sum('seats_needed'))['c'] or 0

        ceremonies = WeddingCeremony.objects.filter(user_id__in=owner_ids)
        docs_count = PlanningDocument.objects.filter(user_id__in=owner_ids).count()
        saved_count = SavedEvent.objects.filter(user=request.user).count()
        recent_activity = PlanningActivitySerializer(
            PlanningActivity.objects.filter(group=ws).select_related('actor')[:10],
            many=True
        ).data

        return Response({
            'workspace': {
                'id': ws.id,
                'name': ws.name,
                'couple_names': couple_names,
                'wedding_date': wedding_date.isoformat() if wedding_date else None,
                'wedding_location': wedding_location,
                'countdown_days': countdown_days,
                'my_role': _user_role_in_group(request.user, ws),
            },
            'tasks': {
                'total': total_tasks,
                'completed': completed_tasks,
                'remaining': remaining_tasks,
                'completion_pct': completion_pct,
                'overdue': overdue_tasks,
                'todays_priorities': priorities,
            },
            'timeline': {
                'upcoming_deadlines': upcoming_deadlines,
                'overdue_milestones': overdue_milestones,
            },
            'vendors': {
                'saved_count': saved_count,
                'enquiry_count': enquiries.count(),
                'quoted_count': enquiries.filter(status=Enquiry.Status.QUOTE, is_cancelled=False).count(),
                'confirmed_bookings': confirmed_qs.count() + Booking.objects.filter(user_id__in=owner_ids, status='CONFIRMED').count(),
            },
            'budget': {
                'planned': float(planned_agg['total'] or 0),
                'committed': float(committed_agg['total_quote'] or 0),
                'paid': paid_total,
            },
            'guests': {
                'rsvp_records': rsvps.count(),
                'attending_guests': attending_guests,
                'seated_guests': seated_guests,
                'has_wedding_card': bool(card),
            },
            'ceremonies_count': ceremonies.count(),
            'documents_count': docs_count,
            'collaborators_count': ws.collaborators.filter(status='ACCEPTED').count() + 1,
            'recent_activity': recent_activity,
        })


class CollectionViewSet(viewsets.ModelViewSet):
    serializer_class = CollectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Collection.objects.filter(user_id__in=_accessible_owner_ids(self.request.user)).order_by('id')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'])
    def add_item(self, request, pk=None):
        collection = self.get_object()
        event_id = request.data.get('event')
        item, _ = CollectionItem.objects.get_or_create(collection=collection, event_id=event_id)
        return Response(CollectionItemSerializer(item).data, status=201)

    @action(detail=True, methods=['post'])
    def remove_item(self, request, pk=None):
        collection = self.get_object()
        event_id = request.data.get('event')
        CollectionItem.objects.filter(collection=collection, event_id=event_id).delete()
        return Response({'message': 'Removed from mood board.'})


class CollectionItemViewSet(viewsets.ModelViewSet):
    serializer_class = CollectionItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CollectionItem.objects.filter(collection__user_id__in=_accessible_owner_ids(self.request.user))


class BudgetCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = BudgetCategorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = BudgetCategory.objects.filter(user_id__in=_accessible_owner_ids(self.request.user)).order_by('id')
        if not qs.exists():
            defaults = [('Photography', 4000), ('Beauty', 2500), ('Venues', 5000), ('Catering', 3500), ('Decor', 1500), ('Other', 500)]
            BudgetCategory.objects.bulk_create([
                BudgetCategory(user=self.request.user, category=cat, planned_amount=amt)
                for cat, amt in defaults
            ])
            qs = BudgetCategory.objects.filter(user=self.request.user).order_by('id')
        return qs

    def perform_create(self, serializer):
        ws = _require_write_access(self.request.user)
        serializer.save(user=ws.created_by)


class SeatingTableViewSet(viewsets.ModelViewSet):
    serializer_class = SeatingTableSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = SeatingTable.objects.filter(user_id__in=_accessible_owner_ids(self.request.user)).prefetch_related('assignments')
        if not qs.exists():
            SeatingTable.objects.bulk_create([
                SeatingTable(user=self.request.user, name='Table 1', capacity=8, order=1),
                SeatingTable(user=self.request.user, name='Table 2', capacity=8, order=2),
                SeatingTable(user=self.request.user, name='Table 3', capacity=8, order=3),
            ])
            qs = SeatingTable.objects.filter(user=self.request.user).prefetch_related('assignments')
        return qs

    def perform_create(self, serializer):
        count = SeatingTable.objects.filter(user=self.request.user).count()
        name = serializer.validated_data.get('name') or f"Table {count + 1}"
        serializer.save(user=self.request.user, name=name, order=count + 1)

    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        table = self.get_object()
        guest_name = (request.data.get('guest_name') or '').strip()
        seats_needed = max(1, int(request.data.get('seats_needed', 1)))
        if not guest_name:
            return Response({'error': 'guest_name is required.'}, status=400)
        used = sum(a.seats_needed for a in table.assignments.exclude(guest_name=guest_name))
        if used + seats_needed > table.capacity:
            return Response({'error': f'{table.name} does not have enough seats.'}, status=400)
        SeatingAssignment.objects.update_or_create(
            user=table.user,
            guest_name=guest_name,
            defaults={'table': table, 'seats_needed': seats_needed}
        )
        return Response(SeatingTableSerializer(self.get_queryset(), many=True).data)

    @action(detail=False, methods=['post'])
    def unassign(self, request):
        guest_name = (request.data.get('guest_name') or '').strip()
        SeatingAssignment.objects.filter(user_id__in=_accessible_owner_ids(request.user), guest_name=guest_name).delete()
        return Response(SeatingTableSerializer(self.get_queryset(), many=True).data)

    @action(detail=False, methods=['post'])
    def clear_all(self, request):
        SeatingAssignment.objects.filter(user_id__in=_accessible_owner_ids(request.user)).delete()
        return Response(SeatingTableSerializer(self.get_queryset(), many=True).data)

    @action(detail=False, methods=['post'])
    def auto_assign(self, request):
        tables = list(self.get_queryset())
        owner_ids = _accessible_owner_ids(request.user)
        attending = RSVP.objects.filter(wedding_card__user_id__in=owner_ids, is_attending=True)
        assigned_names = set(SeatingAssignment.objects.filter(user_id__in=owner_ids).values_list('guest_name', flat=True))
        for rsvp in attending:
            if rsvp.guest_name in assigned_names:
                continue
            seats_needed = max(1, rsvp.guest_count or 1)
            for table in tables:
                used = sum(a.seats_needed for a in table.assignments.all())
                if used + seats_needed <= table.capacity:
                    SeatingAssignment.objects.create(
                        user=table.user,
                        table=table,
                        guest_name=rsvp.guest_name,
                        seats_needed=seats_needed
                    )
                    assigned_names.add(rsvp.guest_name)
                    break
        return Response(SeatingTableSerializer(self.get_queryset(), many=True).data)
