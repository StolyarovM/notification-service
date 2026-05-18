import logging
import requests
from typing import Dict, Any
from django.conf import settings
from django.template import Template, Context

logger = logging.getLogger(__name__)


class BaseNotificationService:
    """Базовый сервис отправки уведомлений"""
    
    def render_template(self, template_string: str, context: Dict[str, Any]) -> str:
        """Рендерит шаблон с контекстом"""
        if not template_string:
            return ""
        template = Template(template_string)
        return template.render(Context(context))
    
    def send(self, notification) -> bool:
        raise NotImplementedError


class EmailService(BaseNotificationService):
    """Сервис отправки Email"""
    
    def send(self, notification) -> bool:
        try:
            from django.core.mail import send_mail
            
            subject = notification.subject
            body = notification.body
            
            if notification.template and notification.context_data:
                subject = self.render_template(notification.template.subject_template, notification.context_data)
                body = self.render_template(notification.template.body_template, notification.context_data)
            
            result = send_mail(
                subject=subject or 'Уведомление',
                message='',
                html_message=body,
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[notification.recipient],
                fail_silently=False,
            )
            
            return result > 0
            
        except Exception as e:
            logger.error(f"Email sending failed: {str(e)}")
            raise


class TelegramService(BaseNotificationService):
    """Сервис отправки Telegram сообщений"""
    
    def send(self, notification) -> bool:
        try:
            body = notification.body
            
            if notification.template and notification.context_data:
                body = self.render_template(notification.template.body_template, notification.context_data)
            
            url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
            
            # Поддерживаем HTML в сообщениях
            payload = {
                'chat_id': notification.recipient,
                'text': body,
                'parse_mode': 'HTML'
            }
            
            response = requests.post(url, json=payload, timeout=10)
            response_data = response.json()
            
            if response.status_code == 200 and response_data.get('ok'):
                return True
            else:
                raise Exception(f"Telegram API error: {response_data.get('description')}")
                
        except Exception as e:
            logger.error(f"Telegram sending failed: {str(e)}")
            raise
    """Сервис отправки Telegram сообщений"""
    
    def send(self, notification) -> bool:
        try:
            body = notification.body
            
            if notification.template and notification.context_data:
                body = self.render_template(notification.template.body_template, notification.context_data)
            
            url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
            
            payload = {
                'chat_id': notification.recipient,
                'text': body,
                'parse_mode': 'HTML'
            }
            
            response = requests.post(url, json=payload, timeout=10)
            response_data = response.json()
            
            if response.status_code == 200 and response_data.get('ok'):
                return True
            else:
                raise Exception(f"Telegram API error: {response_data.get('description')}")
                
        except Exception as e:
            logger.error(f"Telegram sending failed: {str(e)}")
            raise


class SMSService(BaseNotificationService):
    """Сервис отправки SMS через SMS.ru"""
    
    def send(self, notification) -> bool:
        try:
            body = notification.body
            
            if notification.template and notification.context_data:
                body = self.render_template(notification.template.body_template, notification.context_data)
            
            # Очистка номера телефона
            phone = notification.recipient.strip()
            # Убираем все нецифровые символы, кроме + в начале
            if phone.startswith('+'):
                phone = '+' + ''.join(filter(str.isdigit, phone[1:]))
            else:
                phone = ''.join(filter(str.isdigit, phone))
                if len(phone) == 10:
                    phone = '+7' + phone
                elif len(phone) == 11 and phone.startswith('8'):
                    phone = '+7' + phone[1:]
            
            # Проверка валидности номера
            if not phone.startswith('+') or len(phone) < 11:
                raise Exception(f"Неверный формат номера телефона: {phone}")
            
            # Отправка через SMS.ru API
            payload = {
                'api_id': settings.SMS_API_KEY,
                'to': phone,
                'msg': body,
                'json': 1,  # Ответ в JSON формате
                'translit': 0,  # Не переводить в транслит
                'test': getattr(settings, 'SMS_TEST_MODE', 0),  # Тестовый режим
            }
            
            response = requests.post(
                'https://sms.ru/sms/send',
                data=payload,
                timeout=10
            )
            
            if response.status_code != 200:
                raise Exception(f"HTTP ошибка: {response.status_code}")
            
            result = response.json()
            
            # Проверка статуса
            if result.get('status') == 'OK':
                # Получаем информацию о конкретном SMS
                sms_data = result.get('sms', {})
                if sms_data:
                    for phone_key, sms_info in sms_data.items():
                        if sms_info.get('status') == 'OK':
                            logger.info(f"SMS отправлено на {phone}, ID: {sms_info.get('sms_id')}, стоимость: {sms_info.get('cost')} руб.")
                            return True
                        else:
                            error_msg = f"Ошибка отправки на {phone}: код {sms_info.get('status_code')} - {sms_info.get('status_text')}"
                            logger.error(error_msg)
                            raise Exception(error_msg)
                return True
            else:
                error_msg = f"SMS.ru API error: {result.get('status_code')} - {result.get('status_text')}"
                logger.error(error_msg)
                raise Exception(error_msg)
                
        except Exception as e:
            logger.error(f"SMS sending failed: {str(e)}")
            raise
    
    def get_balance(self) -> float:
        """Получить баланс SMS.ru"""
        try:
            response = requests.get(
                'https://sms.ru/my/balance',
                params={
                    'api_id': settings.SMS_API_KEY,
                    'json': 1
                },
                timeout=10
            )
            result = response.json()
            
            if result.get('status') == 'OK':
                return float(result.get('balance', 0))
            else:
                raise Exception(f"Ошибка получения баланса: {result}")
                
        except Exception as e:
            logger.error(f"Get balance failed: {str(e)}")
            raise
    
    def check_sms_cost(self, phone: str, message: str) -> dict:
        """Проверить стоимость SMS перед отправкой"""
        try:
            response = requests.get(
                'https://sms.ru/sms/cost',
                params={
                    'api_id': settings.SMS_API_KEY,
                    'to': phone,
                    'msg': message,
                    'json': 1
                },
                timeout=10
            )
            result = response.json()
            
            if result.get('status') == 'OK':
                return result.get('sms', {})
            else:
                raise Exception(f"Ошибка проверки стоимости: {result}")
                
        except Exception as e:
            logger.error(f"Check cost failed: {str(e)}")
            raise
    
    def get_sms_status(self, sms_id: str) -> dict:
        """Проверить статус отправленного SMS"""
        try:
            response = requests.get(
                'https://sms.ru/sms/status',
                params={
                    'api_id': settings.SMS_API_KEY,
                    'sms_id': sms_id,
                    'json': 1
                },
                timeout=10
            )
            result = response.json()
            
            if result.get('status') == 'OK':
                return result.get('sms', {})
            else:
                raise Exception(f"Ошибка проверки статуса: {result}")
                
        except Exception as e:
            logger.error(f"Get status failed: {str(e)}")
            raise


class NotificationServiceFactory:
    """Фабрика сервисов уведомлений"""
    
    _services = {
        'email': EmailService,
        'telegram': TelegramService,
        'sms': SMSService,
    }
    
    @classmethod
    def get_service(cls, channel: str) -> BaseNotificationService:
        service_class = cls._services.get(channel)
        if not service_class:
            raise ValueError(f"Unknown channel: {channel}")
        return service_class()