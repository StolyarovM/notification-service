from django.db import models
from django.contrib.auth.models import User
import json


class NotificationTemplate(models.Model):
    """Шаблоны уведомлений"""
    CHANNEL_CHOICES = [
        ('email', 'Email'),
        ('telegram', 'Telegram'),
        ('sms', 'SMS'),
    ]
    
    name = models.CharField('Название', max_length=200)
    channel = models.CharField('Канал', max_length=20, choices=CHANNEL_CHOICES)
    subject_template = models.CharField('Шаблон темы', max_length=500, blank=True)
    body_template = models.TextField('Шаблон сообщения')
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлен', auto_now=True)
    
    class Meta:
        verbose_name = 'Шаблон уведомления'
        verbose_name_plural = 'Шаблоны уведомлений'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.get_channel_display()})"


class Notification(models.Model):
    """Уведомления"""
    STATUS_CHOICES = [
        ('pending', 'Ожидает'),
        ('processing', 'В обработке'),
        ('sent', 'Отправлено'),
        ('failed', 'Ошибка'),
        ('delivered', 'Доставлено'),
    ]
    
    CHANNEL_CHOICES = [
        ('email', 'Email'),
        ('telegram', 'Telegram'),
        ('sms', 'SMS'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Низкий'),
        ('medium', 'Средний'),
        ('high', 'Высокий'),
        ('urgent', 'Срочный'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    template = models.ForeignKey(NotificationTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    channel = models.CharField('Канал', max_length=20, choices=CHANNEL_CHOICES)
    recipient = models.CharField('Получатель', max_length=500)
    subject = models.CharField('Тема', max_length=500, blank=True)
    body = models.TextField('Сообщение')
    context_data = models.JSONField('Данные контекста', default=dict, blank=True)
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='pending')
    priority = models.CharField('Приоритет', max_length=20, choices=PRIORITY_CHOICES, default='medium')
    error_message = models.TextField('Ошибка', blank=True)
    task_id = models.CharField('ID задачи', max_length=255, blank=True)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    scheduled_at = models.DateTimeField('Запланировано', null=True, blank=True)
    sent_at = models.DateTimeField('Отправлено', null=True, blank=True)
    
    class Meta:
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'channel']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.get_channel_display()} -> {self.recipient} [{self.status}]"


class NotificationEvent(models.Model):
    """События для триггеров уведомлений"""
    EVENT_TYPES = [
        ('user_registered', 'Регистрация пользователя'),
        ('order_created', 'Создание заказа'),
        ('order_status_changed', 'Изменение статуса заказа'),
        ('payment_received', 'Получение оплаты'),
        ('system_alert', 'Системное оповещение'),
        ('custom', 'Пользовательское событие'),
    ]
    
    name = models.CharField('Название', max_length=200)
    event_type = models.CharField('Тип события', max_length=50, choices=EVENT_TYPES)
    template = models.ForeignKey(NotificationTemplate, on_delete=models.CASCADE)
    is_active = models.BooleanField('Активно', default=True)
    conditions = models.JSONField('Условия', default=dict, blank=True)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    
    class Meta:
        verbose_name = 'Событие'
        verbose_name_plural = 'События'
    
    def __str__(self):
        return f"{self.name} -> {self.template.name}"


class DeliveryLog(models.Model):
    """Логи доставки уведомлений"""
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='delivery_logs')
    status = models.CharField('Статус', max_length=50)
    response = models.JSONField('Ответ сервера', default=dict, blank=True)
    error = models.TextField('Ошибка', blank=True)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    
    class Meta:
        verbose_name = 'Лог доставки'
        verbose_name_plural = 'Логи доставки'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Log for {self.notification.id} at {self.created_at}"