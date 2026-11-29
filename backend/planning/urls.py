from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    PlanningChecklistViewSet, ChecklistItemViewSet, TimelineMilestoneViewSet,
    WeddingCeremonyViewSet, PlanningDocumentViewSet, PlanningCommentViewSet,
    PlanningActivityViewSet, PlanningOverviewView,
    CollectionViewSet, CollectionItemViewSet, EventGroupViewSet, CollaboratorViewSet,
    BudgetCategoryViewSet, SeatingTableViewSet
)

router = DefaultRouter()
router.register(r'checklists', PlanningChecklistViewSet, basename='planning-checklists')
router.register(r'checklist-items', ChecklistItemViewSet, basename='checklist-items')
router.register(r'timeline-milestones', TimelineMilestoneViewSet, basename='timeline-milestones')
router.register(r'ceremonies', WeddingCeremonyViewSet, basename='wedding-ceremonies')
router.register(r'documents', PlanningDocumentViewSet, basename='planning-documents')
router.register(r'comments', PlanningCommentViewSet, basename='planning-comments')
router.register(r'activities', PlanningActivityViewSet, basename='planning-activities')
router.register(r'collections', CollectionViewSet, basename='collections')
router.register(r'collection-items', CollectionItemViewSet, basename='collection-items')
router.register(r'groups', EventGroupViewSet, basename='event-groups')
router.register(r'collaborators', CollaboratorViewSet, basename='collaborators')
router.register(r'budgets', BudgetCategoryViewSet, basename='budgets')
router.register(r'seating-tables', SeatingTableViewSet, basename='seating-tables')

urlpatterns = [
    path('overview/', PlanningOverviewView.as_view(), name='planning-overview'),
    path('', include(router.urls)),
]
