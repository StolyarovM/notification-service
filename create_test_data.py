import os
import django
import random
from datetime import timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import NotificationTemplate, Notification, NotificationEvent
from django.utils import timezone

# Очистка старых данных
Notification.objects.all().delete()
NotificationEvent.objects.all().delete()
NotificationTemplate.objects.all().delete()

print("🧹 Старые данные удалены")

# Создание шаблонов
templates = [
    NotificationTemplate(
        name='Приветствие по Email',
        channel='email',
        subject_template='Добро пожаловать, {{ username }}!',
        body_template='<h1>Здравствуйте, {{ username }}!</h1><p>Спасибо за регистрацию в нашем сервисе.</p>'
    ),
    NotificationTemplate(
        name='Уведомление о заказе',
        channel='telegram',
        body_template='🎉 Заказ #{{ order_id }} оформлен!\nСумма: {{ amount }} руб.\nСтатус: {{ status }}'
    ),
    NotificationTemplate(
        name='SMS о готовности',
        channel='sms',
        body_template='Ваш заказ #{{ order_id }} на сумму {{ amount }} руб. готов к выдаче.'
    ),
    NotificationTemplate(
        name='Системное оповещение',
        channel='email',
        subject_template='⚠️ {{ alert_type }}',
        body_template='<h2>{{ alert_type }}</h2><p>{{ message }}</p><p>Время: {{ timestamp }}</p>'
    ),
]

for template in templates:
    template.save()
    print(f"✅ Создан шаблон: {template.name}")

# Создание событий
for template in NotificationTemplate.objects.all():
    NotificationEvent.objects.create(
        name=f'Событие: {template.name}',
        event_type='custom',
        template=template,
        is_active=True
    )
    print(f"✅ Создано событие для: {template.name}")

# Создание тестовых уведомлений
statuses = ['pending', 'sent', 'delivered', 'failed', 'processing']
priorities = ['low', 'medium', 'high', 'urgent']
channels = ['email', 'telegram', 'sms']

for i in range(25):
    channel = random.choice(channels)
    notification = Notification.objects.create(
        channel=channel,
        recipient=f'user{i}@example.com' if channel == 'email' else f'user{i}',
        subject=f'Тестовое уведомление #{i+1}',
        body=f'<p>Это автоматически созданное уведомление номер {i+1}</p>',
        status=random.choice(statuses),
        priority=random.choice(priorities),
        created_at=timezone.now() - timedelta(hours=random.randint(1, 72)),
    )
    print(f"✅ Уведомление #{i+1}: {channel} -> {notification.recipient} [{notification.status}]")

print(f"\n📊 Статистика:")
print(f"   Шаблонов: {NotificationTemplate.objects.count()}")
print(f"   Событий: {NotificationEvent.objects.count()}")
print(f"   Уведомлений: {Notification.objects.count()}")
print("\n🎉 Тестовые данные успешно созданы!")
print("\n📱 Откройте в браузере:")
print("   http://127.0.0.1:8000")
print("   http://127.0.0.1:8000/admin")