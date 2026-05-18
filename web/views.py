from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Count, Q
from django.utils import timezone
from datetime import timedelta
from core.models import Notification, NotificationTemplate, NotificationEvent
from core.tasks import send_notification, process_event


def dashboard(request):
    """Главная страница - дашборд"""
    # Статистика
    total_notifications = Notification.objects.count()
    today_notifications = Notification.objects.filter(
        created_at__gte=timezone.now() - timedelta(days=1)
    ).count()
    
    status_stats = Notification.objects.values('status').annotate(
        count=Count('status')
    )
    
    channel_stats = Notification.objects.values('channel').annotate(
        count=Count('channel')
    )
    
    # Последние уведомления
    recent_notifications = Notification.objects.all()[:10]
    
    # Статистика по дням
    last_7_days = timezone.now() - timedelta(days=7)
    daily_stats = Notification.objects.filter(
        created_at__gte=last_7_days
    ).extra({
        'date': "date(created_at)"
    }).values('date').annotate(count=Count('id')).order_by('date')
    
    context = {
        'total_notifications': total_notifications,
        'today_notifications': today_notifications,
        'status_stats': {stat['status']: stat['count'] for stat in status_stats},
        'channel_stats': {stat['channel']: stat['count'] for stat in channel_stats},
        'recent_notifications': recent_notifications,
        'daily_stats': list(daily_stats),
    }
    
    return render(request, 'web/dashboard.html', context)


def notification_list(request):
    """Список уведомлений"""
    notifications = Notification.objects.all()
    
    # Фильтры
    status_filter = request.GET.get('status')
    channel_filter = request.GET.get('channel')
    search_query = request.GET.get('search')
    
    if status_filter:
        notifications = notifications.filter(status=status_filter)
    if channel_filter:
        notifications = notifications.filter(channel=channel_filter)
    if search_query:
        notifications = notifications.filter(
            Q(recipient__icontains=search_query) |
            Q(body__icontains=search_query)
        )
    
    context = {
        'notifications': notifications,
        'current_status': status_filter,
        'current_channel': channel_filter,
        'search_query': search_query,
    }
    
    return render(request, 'web/notification_list.html', context)


def notification_create(request):
    """Создание уведомления"""
    if request.method == 'POST':
        channel = request.POST.get('channel')
        recipient = request.POST.get('recipient')
        subject = request.POST.get('subject', '')
        body = request.POST.get('body')
        priority = request.POST.get('priority', 'medium')
        template_id = request.POST.get('template')
        
        notification = Notification.objects.create(
            channel=channel,
            recipient=recipient,
            subject=subject,
            body=body,
            priority=priority,
            template_id=template_id if template_id else None,
        )
        
        # Отправляем асинхронно
        send_notification.delay(notification.id)
        
        messages.success(request, 'Уведомление создано и отправлено!')
        return redirect('web:notification-list')
    
    templates = NotificationTemplate.objects.all()
    context = {'templates': templates}
    return render(request, 'web/notification_create.html', context)


def notification_resend(request, pk):
    """Переотправка уведомления"""
    notification = get_object_or_404(Notification, pk=pk)
    
    if notification.status == 'failed':
        notification.status = 'pending'
        notification.error_message = ''
        notification.save()
        send_notification.delay(notification.id)
        messages.success(request, 'Уведомление поставлено в очередь на повторную отправку')
    else:
        messages.error(request, 'Можно переотправить только неудачные уведомления')
    
    return redirect('web:notification-list')


def template_list(request):
    """Список шаблонов"""
    templates = NotificationTemplate.objects.all()
    
    channel_filter = request.GET.get('channel')
    if channel_filter:
        templates = templates.filter(channel=channel_filter)
    
    context = {
        'templates': templates,
        'current_channel': channel_filter,
    }
    
    return render(request, 'web/template_list.html', context)


def template_create(request):
    """Создание шаблона"""
    if request.method == 'POST':
        template = NotificationTemplate.objects.create(
            name=request.POST.get('name'),
            channel=request.POST.get('channel'),
            subject_template=request.POST.get('subject_template', ''),
            body_template=request.POST.get('body_template'),
        )
        
        messages.success(request, 'Шаблон создан успешно!')
        return redirect('web:template-list')
    
    return render(request, 'web/template_create.html')


def trigger_event(request):
    """Ручной вызов события"""
    if request.method == 'POST':
        event_name = request.POST.get('event_name')
        
        if event_name:
            # Создаем контекст из формы
            context_data = {
                'username': request.POST.get('username', ''),
                'recipient': request.POST.get('recipient', ''),
                'order_id': request.POST.get('order_id', ''),
                'amount': request.POST.get('amount', ''),
                'message': request.POST.get('message', ''),
            }
            
            # Убираем пустые значения
            context_data = {k: v for k, v in context_data.items() if v}
            
            process_event.delay(event_name, context_data)
            messages.success(request, f'Событие {event_name} запущено!')
        
        return redirect('web:dashboard')
    
    events = NotificationEvent.objects.filter(is_active=True)
    context = {'events': events}
    return render(request, 'web/trigger_event.html', context)