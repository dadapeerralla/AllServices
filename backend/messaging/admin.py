from django.contrib import admin

from .models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ('sender', 'body', 'created_at', 'read_at')


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('id', 'consumer', 'provider', 'last_message_at', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('consumer__username', 'provider__username')
    inlines = [MessageInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'sender', 'short_body', 'created_at', 'read_at')
    list_filter = ('created_at',)
    search_fields = ('sender__username', 'body')

    @admin.display(description='Body')
    def short_body(self, obj):
        return obj.body[:60]
