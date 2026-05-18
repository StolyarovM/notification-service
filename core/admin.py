from django.contrib import admin
from .models import Notification, NotificationTemplate, NotificationEvent, DeliveryLog


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'channel', 'created_at']
    list_filter = ['channel']
    search_fields = ['name']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['id', 'channel', 'recipient', 'status', 'priority', 'created_at']
    list_filter = ['channel', 'status', 'priority']
    search_fields = ['recipient', 'body']
    readonly_fields = ['task_id', 'error_message']
    actions = ['resend_notifications']
    
    def resend_notifications(self, request, queryset):
        from .tasks import send_notification
        for notification in queryset.filter(status='failed'):
            notification.status = 'pending'
            notification.save()
            send_notification.delay(notification.id)
        self.message_user(request, f"Переотправлено {queryset.count()} уведомлений")
    resend_notifications.short_description = "Переотправить уведомления"


@admin.register(NotificationEvent)
class NotificationEventAdmin(admin.ModelAdmin):
    list_display = ['name', 'event_type', 'template', 'is_active']
    list_filter = ['event_type', 'is_active']


@admin.register(DeliveryLog)
class DeliveryLogAdmin(admin.ModelAdmin):
    list_display = ['notification', 'status', 'created_at']
    list_filter = ['status']
    readonly_fields = ['notification', 'status', 'response', 'error', 'created_at']