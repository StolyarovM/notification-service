import logging
from datetime import datetime
from celery import shared_task
from django.utils import timezone
from .models import Notification, DeliveryLog
from .services import NotificationServiceFactory

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_notification(self, notification_id):
    """Отправка уведомления"""
    try:
        notification = Notification.objects.get(id=notification_id)
        
        # Проверяем статус
        if notification.status != 'pending':
            logger.warning(f"Notification {notification_id} is not in pending state")
            return
        
        # Обновляем статус
        notification.status = 'processing'
        notification.task_id = self.request.id
        notification.save()
        
        # Получаем сервис
        service = NotificationServiceFactory.get_service(notification.channel)
        
        try:
            # Отправляем
            success = service.send(notification)
            
            if success:
                notification.status = 'sent'
                notification.sent_at = timezone.now()
                
                # Создаем лог доставки
                DeliveryLog.objects.create(
                    notification=notification,
                    status='success',
                    response={'message': f'Notification sent via {notification.channel}'}
                )
                
                # Для Telegram сразу ставим delivered
                if notification.channel == 'telegram':
                    notification.status = 'delivered'
                
                # Для email и sms проверяем доставку позже
                elif notification.channel in ['email', 'sms']:
                    check_delivery.apply_async(
                        args=[notification.id],
                        countdown=60
                    )
            else:
                raise Exception("Failed to send notification")
                
        except Exception as e:
            logger.error(f"Error sending notification {notification_id}: {str(e)}")
            
            if self.request.retries < self.max_retries:
                notification.status = 'pending'
                notification.error_message = str(e)
                notification.save()
                raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))
            else:
                notification.status = 'failed'
                notification.error_message = str(e)
                
                DeliveryLog.objects.create(
                    notification=notification,
                    status='failed',
                    error=str(e)
                )
        
        notification.save()
        return f"Notification {notification_id} processed: {notification.status}"
        
    except Notification.DoesNotExist:
        logger.error(f"Notification {notification_id} not found")
        return f"Notification {notification_id} not found"

@shared_task
def check_delivery(notification_id):
    """Проверка доставки уведомления"""
    try:
        notification = Notification.objects.get(id=notification_id)
        
        # Имитация проверки доставки
        # В реальном приложении здесь была бы интеграция с API провайдеров
        
        notification.status = 'delivered'
        notification.save()
        
        DeliveryLog.objects.create(
            notification=notification,
            status='delivered',
            response={'message': 'Delivery confirmed'}
        )
        
        return f"Delivery confirmed for notification {notification_id}"
        
    except Notification.DoesNotExist:
        logger.error(f"Notification {notification_id} not found")
        return f"Notification {notification_id} not found"


@shared_task
def process_event(event_type, context_data):
    """Обработка события и создание уведомлений"""
    from .models import NotificationEvent, Notification
    
    events = NotificationEvent.objects.filter(
        event_type=event_type,
        is_active=True
    )
    
    created_notifications = []
    
    for event in events:
        # Проверяем условия (если есть)
        if event.conditions:
            # Простая проверка условий (можно расширить)
            for key, value in event.conditions.items():
                if context_data.get(key) != value:
                    continue
        
        # Создаем уведомление
        notification = Notification.objects.create(
            template=event.template,
            channel=event.template.channel,
            recipient=context_data.get('recipient', ''),
            subject=event.template.subject_template,
            body=event.template.body_template,
            context_data=context_data,
            priority=context_data.get('priority', 'medium'),
        )
        
        # Отправляем в зависимости от приоритета
        if notification.priority in ['high', 'urgent']:
            send_notification.delay(notification.id)
        else:
            send_notification.apply_async(
                args=[notification.id],
                countdown=10  # Небольшая задержка для обычных
            )
        
        created_notifications.append(notification.id)
    
    return f"Created notifications: {created_notifications}"


@shared_task
def send_bulk_notifications(notification_ids):
    """Отправка группы уведомлений"""
    results = []
    
    for notification_id in notification_ids:
        # Запускаем с небольшой задержкой между уведомлениями
        task = send_notification.apply_async(
            args=[notification_id],
            countdown=len(results) * 2  # 2 секунды между уведомлениями
        )
        results.append(task.id)
    
    return f"Queued {len(results)} notifications for sending"


@shared_task
def clean_old_notifications(days=30):
    """Очистка старых уведомлений"""
    from datetime import timedelta
    
    cutoff_date = timezone.now() - timedelta(days=days)
    
    # Удаляем старые отправленные/ошибочные уведомления
    deleted_count = Notification.objects.filter(
        created_at__lt=cutoff_date,
        status__in=['sent', 'delivered', 'failed']
    ).delete()[0]
    
    return f"Deleted {deleted_count} old notifications"