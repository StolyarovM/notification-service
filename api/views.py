from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from core.models import Notification, NotificationTemplate, NotificationEvent
from core.tasks import send_notification, process_event, send_bulk_notifications
from .serializers import (
    NotificationSerializer, 
    NotificationTemplateSerializer,
    NotificationEventSerializer,
    NotificationCreateSerializer
)


class NotificationTemplateViewSet(viewsets.ModelViewSet):
    """API для шаблонов уведомлений"""
    queryset = NotificationTemplate.objects.all()
    serializer_class = NotificationTemplateSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        channel = self.request.query_params.get('channel')
        if channel:
            queryset = queryset.filter(channel=channel)
        return queryset


class NotificationViewSet(viewsets.ModelViewSet):
    """API для уведомлений"""
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    
    def get_serializer_class(self):
        if self.action == 'create':
            return NotificationCreateSerializer
        return self.serializer_class
    
    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        
        # Фильтрация
        if 'status' in params:
            queryset = queryset.filter(status=params['status'])
        if 'channel' in params:
            queryset = queryset.filter(channel=params['channel'])
        if 'priority' in params:
            queryset = queryset.filter(priority=params['priority'])
        
        return queryset
    
    def perform_create(self, serializer):
        notification = serializer.save()
        # Отправляем уведомление асинхронно
        send_notification.delay(notification.id)
    
    @action(detail=True, methods=['post'])
    def resend(self, request, pk=None):
        """Переотправка уведомления"""
        notification = self.get_object()
        
        if notification.status == 'failed':
            notification.status = 'pending'
            notification.error_message = ''
            notification.save()
            send_notification.delay(notification.id)
            return Response({'status': 'Notification queued for resend'})
        
        return Response(
            {'error': 'Only failed notifications can be resent'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @action(detail=False, methods=['post'])
    def bulk_send(self, request):
        """Массовая отправка уведомлений"""
        notification_ids = request.data.get('notification_ids', [])
        
        if not notification_ids:
            return Response(
                {'error': 'notification_ids is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        task = send_bulk_notifications.delay(notification_ids)
        
        return Response({
            'task_id': task.id,
            'message': f'Queued {len(notification_ids)} notifications'
        })


class NotificationEventViewSet(viewsets.ModelViewSet):
    """API для событий-триггеров"""
    queryset = NotificationEvent.objects.all()
    serializer_class = NotificationEventSerializer
    
    @action(detail=False, methods=['post'])
    def trigger(self, request):
        """Ручной триггер события"""
        event_type = request.data.get('event_type')
        context_data = request.data.get('context_data', {})
        
        if not event_type:
            return Response(
                {'error': 'event_type is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        result = process_event.delay(event_type, context_data)
        
        return Response({
            'task_id': result.id,
            'message': f'Event {event_type} triggered'
        })