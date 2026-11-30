from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Conversation, Message
from .serializers import (
    ConversationSerializer, ConversationStartSerializer, MessageSerializer,
)


def _conversations_for(user):
    return Conversation.objects.filter(
        Q(consumer=user) | Q(provider=user)
    ).select_related('consumer', 'provider')


class ConversationListCreateView(generics.ListCreateAPIView):
    """
    GET  — list the authenticated user's conversations (most recent first).
    POST — start (or resume) a conversation with another user: {recipient_id, message?}.
    """
    serializer_class   = ConversationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None

    def get_queryset(self):
        return _conversations_for(self.request.user)

    @extend_schema(request=ConversationStartSerializer,
                   responses={201: ConversationSerializer}, summary='Start a conversation')
    def post(self, request, *args, **kwargs):
        ser = ConversationStartSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        conversation = ser.save()
        return Response(ConversationSerializer(conversation, context={'request': request}).data,
                        status=status.HTTP_201_CREATED)


class ConversationDetailView(generics.RetrieveAPIView):
    serializer_class   = ConversationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _conversations_for(self.request.user)


class MessageListCreateView(generics.ListCreateAPIView):
    """Messages in a conversation. Listing marks the other party's messages as read."""
    serializer_class   = MessageSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None

    def get_conversation(self):
        conversation = _conversations_for(self.request.user).filter(pk=self.kwargs['pk']).first()
        if conversation is None:
            from rest_framework.exceptions import NotFound
            raise NotFound('Conversation not found.')
        return conversation

    def get_queryset(self):
        conversation = self.get_conversation()
        # Mark inbound messages as read for the current user.
        unread = conversation.messages.filter(is_read=False).exclude(sender=self.request.user)
        unread.update(is_read=True, read_at=timezone.now())
        return conversation.messages.select_related('sender')

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['request'] = self.request
        return ctx

    @extend_schema(request=MessageSerializer, responses={201: MessageSerializer}, summary='Send a message')
    def create(self, request, *args, **kwargs):
        conversation = self.get_conversation()
        body = (request.data.get('body') or '').strip()
        if not body:
            return Response({'body': ['Message cannot be empty.']}, status=status.HTTP_400_BAD_REQUEST)
        message = Message.objects.create(conversation=conversation, sender=request.user, body=body)
        conversation.last_message_at = timezone.now()
        conversation.save(update_fields=['last_message_at', 'updated_at'])
        other = conversation.other_party(request.user)
        from notifications.services import notify
        notify(other, f'New message from {request.user.get_full_name() or request.user.username}',
               body[:140], category='message', email=False)
        return Response(MessageSerializer(message, context={'request': request}).data,
                        status=status.HTTP_201_CREATED)


class MessageUnreadCountView(APIView):
    """Total unread messages for the authenticated user across all conversations."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='Unread message count')},
                   summary='Total unread messages')
    def get(self, request):
        count = Message.objects.filter(
            is_read=False,
        ).filter(
            Q(conversation__consumer=request.user) | Q(conversation__provider=request.user)
        ).exclude(sender=request.user).count()
        return Response({'unread': count})
