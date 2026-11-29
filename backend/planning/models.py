from django.db import models
from django.conf import settings
from django.utils import timezone
from events.models import Event, Enquiry


class EventGroup(models.Model):
    name = models.CharField(max_length=255, default='Our Wedding Workspace')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_groups')
    couple_names = models.CharField(max_length=255, blank=True, default='')
    wedding_date = models.DateField(null=True, blank=True)
    wedding_location = models.CharField(max_length=255, blank=True, default='')
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.couple_names or self.name


class Collaborator(models.Model):
    class Role(models.TextChoices):
        OWNER = 'OWNER', 'Owner'
        CO_PLANNER = 'CO_PLANNER', 'Co-Planner'
        PLANNER = 'PLANNER', 'Wedding Planner'
        FAMILY = 'FAMILY', 'Family Member'
        VIEWER = 'VIEWER', 'View Only'

    class InviteStatus(models.TextChoices):
        ACCEPTED = 'ACCEPTED', 'Accepted'
        PENDING = 'PENDING', 'Pending'

    group = models.ForeignKey(EventGroup, on_delete=models.CASCADE, related_name='collaborators')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='planning_memberships')
    role = models.CharField(max_length=30, choices=Role.choices, default=Role.FAMILY)
    status = models.CharField(max_length=20, choices=InviteStatus.choices, default=InviteStatus.ACCEPTED)
    invited_email = models.EmailField(blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('group', 'user')

    def __str__(self):
        return f"{self.user.username} ({self.role}) in {self.group.name}"


class WeddingCeremony(models.Model):
    class EventType(models.TextChoices):
        ENGAGEMENT = 'ENGAGEMENT', 'Engagement'
        MEHNDI = 'MEHNDI', 'Mehndi'
        HALDI = 'HALDI', 'Haldi'
        SANGEET = 'SANGEET', 'Sangeet'
        WEDDING = 'WEDDING', 'Wedding Ceremony'
        RECEPTION = 'RECEPTION', 'Reception'
        CUSTOM = 'CUSTOM', 'Custom Ceremony'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='ceremonies')
    group = models.ForeignKey(EventGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name='ceremonies')
    event_type = models.CharField(max_length=30, choices=EventType.choices, default=EventType.CUSTOM)
    title = models.CharField(max_length=255)
    event_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    venue_name = models.CharField(max_length=255, blank=True, default='')
    venue_address = models.TextField(blank=True, default='')
    guest_estimate = models.PositiveIntegerField(default=100)
    budget_allocation = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    schedule_notes = models.TextField(blank=True, default='')
    assigned_enquiries = models.ManyToManyField(Enquiry, blank=True, related_name='ceremonies')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['event_date', 'start_time', 'id']
        indexes = [
            models.Index(fields=['user', 'event_date'], name='idx_ceremony_user_date'),
        ]

    def __str__(self):
        return f"{self.title} ({self.event_type})"


class PlanningChecklist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='checklists')
    title = models.CharField(max_length=255, default="My Event Checklist")
    category = models.CharField(max_length=80, default='General')
    ceremony = models.ForeignKey(WeddingCeremony, on_delete=models.SET_NULL, null=True, blank=True, related_name='checklists')
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.title} - {self.user.username}"


class ChecklistItem(models.Model):
    class Priority(models.TextChoices):
        HIGH = 'HIGH', 'High'
        MEDIUM = 'MEDIUM', 'Medium'
        LOW = 'LOW', 'Low'

    checklist = models.ForeignKey(PlanningChecklist, on_delete=models.CASCADE, related_name='items')
    ceremony = models.ForeignKey(WeddingCeremony, on_delete=models.SET_NULL, null=True, blank=True, related_name='checklist_items')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    due_date = models.DateField(null=True, blank=True)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM)
    assignee_name = models.CharField(max_length=120, blank=True, default='')
    assignee_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tasks')
    subtasks = models.JSONField(default=list, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['sort_order', 'id']
        indexes = [
            models.Index(fields=['checklist', 'is_completed', 'due_date'], name='idx_task_chk_done_due'),
            models.Index(fields=['priority', 'due_date'], name='idx_task_prio_due'),
        ]

    def __str__(self):
        return self.title


class TimelineMilestone(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='timeline_milestones')
    ceremony = models.ForeignKey(WeddingCeremony, on_delete=models.SET_NULL, null=True, blank=True, related_name='milestones')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    category = models.CharField(max_length=80, default='General')
    due_date = models.DateField(null=True, blank=True)
    reminder_days_before = models.PositiveIntegerField(default=7)
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ['due_date', 'id']
        indexes = [
            models.Index(fields=['user', 'due_date', 'is_completed'], name='idx_mile_user_due_done'),
        ]

    def __str__(self):
        return f"{self.title} - {self.user.username}"


class PlanningDocument(models.Model):
    class DocType(models.TextChoices):
        QUOTATION = 'QUOTATION', 'Vendor Quotation'
        AGREEMENT = 'AGREEMENT', 'Booking Agreement'
        CONTRACT = 'CONTRACT', 'Contract'
        RECEIPT = 'RECEIPT', 'Receipt'
        INVOICE = 'INVOICE', 'Invoice'
        PAYMENT_PROOF = 'PAYMENT_PROOF', 'Payment Proof'
        OTHER = 'OTHER', 'Other Document'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='planning_documents')
    group = models.ForeignKey(EventGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents')
    title = models.CharField(max_length=255)
    doc_type = models.CharField(max_length=30, choices=DocType.choices, default=DocType.OTHER)
    enquiry = models.ForeignKey(Enquiry, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents')
    ceremony = models.ForeignKey(WeddingCeremony, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents')
    file = models.FileField(upload_to='planning_docs/', null=True, blank=True)
    external_url = models.URLField(blank=True, default='')
    notes = models.TextField(blank=True, default='')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at', '-id']
        indexes = [
            models.Index(fields=['user', 'doc_type', '-uploaded_at'], name='idx_doc_user_type_dt'),
        ]

    def __str__(self):
        return f"{self.title} ({self.doc_type})"


class PlanningComment(models.Model):
    group = models.ForeignKey(EventGroup, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='planning_comments')
    target_type = models.CharField(max_length=40, default='workspace')
    target_id = models.IntegerField(default=0)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['group', 'target_type', 'target_id'], name='idx_comment_grp_target'),
        ]


class PlanningActivity(models.Model):
    group = models.ForeignKey(EventGroup, on_delete=models.CASCADE, related_name='activities')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='planning_activities')
    action = models.CharField(max_length=255)
    entity_type = models.CharField(max_length=40, default='workspace')
    entity_id = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['group', '-created_at'], name='idx_act_grp_created'),
        ]


class Collection(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='collections')
    title = models.CharField(max_length=255)
    palette = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.user.username}"


class CollectionItem(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name='items')
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('collection', 'event')

    def __str__(self):
        return f"{self.event.title} in {self.collection.title}"


class BudgetCategory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='budget_categories')
    category = models.CharField(max_length=60)
    planned_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)

    class Meta:
        unique_together = ('user', 'category')

    def __str__(self):
        return f"{self.user.username} - {self.category}: {self.planned_amount}"


class SeatingTable(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='seating_tables')
    name = models.CharField(max_length=80)
    capacity = models.PositiveIntegerField(default=8)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.name} ({self.capacity})"


class SeatingAssignment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='seating_assignments')
    table = models.ForeignKey(SeatingTable, on_delete=models.CASCADE, related_name='assignments')
    guest_name = models.CharField(max_length=255)
    seats_needed = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ('user', 'guest_name')

    def __str__(self):
        return f"{self.guest_name} -> {self.table.name}"
