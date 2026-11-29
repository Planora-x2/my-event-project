from rest_framework import serializers
from .models import (
    PlanningChecklist, ChecklistItem, TimelineMilestone, WeddingCeremony,
    PlanningDocument, PlanningComment, PlanningActivity,
    Collection, CollectionItem, EventGroup, Collaborator,
    BudgetCategory, SeatingTable, SeatingAssignment
)


class ChecklistItemSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source='checklist.category', read_only=True)
    checklist_title = serializers.CharField(source='checklist.title', read_only=True)
    ceremony_title = serializers.CharField(source='ceremony.title', read_only=True)

    class Meta:
        model = ChecklistItem
        fields = '__all__'
        read_only_fields = ['checklist']


class PlanningChecklistSerializer(serializers.ModelSerializer):
    items = ChecklistItemSerializer(many=True, read_only=True)
    ceremony_title = serializers.CharField(source='ceremony.title', read_only=True)

    class Meta:
        model = PlanningChecklist
        fields = '__all__'
        read_only_fields = ['user']


class TimelineMilestoneSerializer(serializers.ModelSerializer):
    ceremony_title = serializers.CharField(source='ceremony.title', read_only=True)

    class Meta:
        model = TimelineMilestone
        fields = '__all__'
        read_only_fields = ['user']


class WeddingCeremonySerializer(serializers.ModelSerializer):
    assigned_vendors = serializers.SerializerMethodField()

    class Meta:
        model = WeddingCeremony
        fields = '__all__'
        read_only_fields = ['user', 'group']

    def get_assigned_vendors(self, obj):
        return [
            {
                'enquiry_id': e.id,
                'title': e.event.title,
                'category': e.event.category,
                'status': 'CANCELLED' if e.is_cancelled else e.status,
                'quote_amount': float(e.quote_amount or 0),
            }
            for e in obj.assigned_enquiries.select_related('event').all()
        ]


class PlanningDocumentSerializer(serializers.ModelSerializer):
    enquiry_title = serializers.CharField(source='enquiry.event.title', read_only=True)
    ceremony_title = serializers.CharField(source='ceremony.title', read_only=True)

    class Meta:
        model = PlanningDocument
        fields = '__all__'
        read_only_fields = ['user', 'group', 'uploaded_at']


class CollaboratorSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Collaborator
        fields = '__all__'
        read_only_fields = ['group']


class PlanningCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.username', read_only=True)

    class Meta:
        model = PlanningComment
        fields = '__all__'
        read_only_fields = ['group', 'author', 'created_at']


class PlanningActivitySerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = PlanningActivity
        fields = '__all__'
        read_only_fields = ['group', 'actor', 'created_at']


class EventGroupSerializer(serializers.ModelSerializer):
    collaborators = CollaboratorSerializer(many=True, read_only=True)
    owner_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = EventGroup
        fields = '__all__'
        read_only_fields = ['created_by']


class CollectionItemSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source='event.title', read_only=True)

    class Meta:
        model = CollectionItem
        fields = '__all__'
        read_only_fields = ['collection']


class CollectionSerializer(serializers.ModelSerializer):
    items = CollectionItemSerializer(many=True, read_only=True)

    class Meta:
        model = Collection
        fields = '__all__'
        read_only_fields = ['user']


class BudgetCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetCategory
        fields = '__all__'
        read_only_fields = ['user']


class SeatingAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SeatingAssignment
        fields = '__all__'
        read_only_fields = ['user']


class SeatingTableSerializer(serializers.ModelSerializer):
    assignments = SeatingAssignmentSerializer(many=True, read_only=True)

    class Meta:
        model = SeatingTable
        fields = '__all__'
        read_only_fields = ['user']
