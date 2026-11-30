from django.urls import path

from .views import (
    ConversationDetailView, ConversationListCreateView,
    MessageListCreateView, MessageUnreadCountView,
)

urlpatterns = [
    path('conversations/',                       ConversationListCreateView.as_view(), name='conversation-list'),
    path('conversations/<int:pk>/',              ConversationDetailView.as_view(),     name='conversation-detail'),
    path('conversations/<int:pk>/messages/',     MessageListCreateView.as_view(),      name='conversation-messages'),
    path('unread-count/',                        MessageUnreadCountView.as_view(),     name='message-unread'),
]
