from rest_framework import serializers
from core.models import Notification, NotificationTemplate, NotificationEvent


class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class NotificationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['channel', 'recipient', 'subject', 'body', 'template', 'context_data', 'priority', 'scheduled_at']
    
    def validate(self, data):
        if not data.get('body') and not data.get('template'):
            raise serializers.ValidationError("Either body or template is required")
        return data


class NotificationSerializer(serializers.ModelSerializer):
    template_name = serializers.CharField(source='template.name', read_only=True)
    
    class Meta:
        model = Notification
        fields = '__all__'
        read_only_fields = ['task_id', 'error_message', 'sent_at', 'created_at']


class NotificationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationEvent
        fields = '__all__'
        read_only_fields = ['created_at']