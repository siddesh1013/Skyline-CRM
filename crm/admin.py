from django.contrib import admin
from .models import Customer, Lead, Task
@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display=('name','company','email','city','created_at')
    search_fields=('name','company','email')
@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display=('title','customer','status','source','value')
    list_filter=('status','source')
    search_fields=('title','customer__name')
@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display=('title','lead','due_date','priority','status')
    list_filter=('priority','status')
    search_fields=('title','lead__title')
