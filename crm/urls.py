
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    path('leads/export/', views.export_leads, name='export_leads'),

    path('leads/kanban/', views.kanban, name='kanban'),

    path('leads/<int:pk>/status/', views.update_lead_status, name='update_lead_status'),

    path('tasks/<int:pk>/complete/', views.complete_task, name='complete_task'),

    path('<str:kind>/', views.records, name='records'),

    path('<str:kind>/new/', views.edit, name='create'),

    path('<str:kind>/<int:pk>/', views.detail, name='detail'),

    path('<str:kind>/<int:pk>/edit/', views.edit, name='edit'),

    path('<str:kind>/<int:pk>/delete/', views.delete, name='delete'),
]
