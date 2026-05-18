from django.urls import path
from . import views

app_name = 'web'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('notifications/', views.notification_list, name='notification-list'),
    path('notifications/create/', views.notification_create, name='notification-create'),
    path('notifications/<int:pk>/resend/', views.notification_resend, name='notification-resend'),
    path('templates/', views.template_list, name='template-list'),
    path('templates/create/', views.template_create, name='template-create'),
    path('trigger-event/', views.trigger_event, name='trigger-event'),
]