import csv
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Count, Sum
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from .models import Customer, Lead, Task
from .forms import CustomerForm, LeadForm, TaskForm

MODULES = {
 'customers': (Customer, CustomerForm, 'Customer', ['name','company','email','city','phone']),
 'leads': (Lead, LeadForm, 'Lead', ['title','customer__name','customer__company','notes']),
 'tasks': (Task, TaskForm, 'Task', ['title','lead__title','lead__customer__name']),
}
def module_config(kind):
    if kind not in MODULES:
        raise Http404('Unknown module')
    return MODULES[kind]

def base_queryset(kind):
    model, _, _, _ = module_config(kind)
    if kind == 'leads': return model.objects.select_related('customer')
    if kind == 'tasks': return model.objects.select_related('lead','lead__customer')
    return model.objects.all()

def filtered_queryset(request, kind):
    model, _, _, fields = module_config(kind)
    qs = base_queryset(kind)
    query = request.GET.get('q','').strip()
    status = request.GET.get('status','')
    if query:
        predicate = Q()
        for field in fields:
            predicate |= Q(**{field+'__icontains':query})
        qs = qs.filter(predicate)
    choices = model.Status.choices if kind != 'customers' else []
    if status in dict(choices):
        qs = qs.filter(status=status)
    else: status = ''
    return qs, query, status, choices

@login_required
def dashboard(request):
    today=timezone.localdate()
    total=Lead.objects.count()
    won=Lead.objects.filter(status=Lead.Status.WON)
    lost=Lead.objects.filter(status=Lead.Status.LOST).count()
    won_count=won.count()
    active=Lead.objects.exclude(status__in=[Lead.Status.WON,Lead.Status.LOST])
    counts={r['status']:r['n'] for r in Lead.objects.values('status').annotate(n=Count('pk'))}
    source_counts={r['source']:r['n'] for r in Lead.objects.values('source').annotate(n=Count('pk'))}
    stages=[{'label':label,'count':counts.get(key,0),'pct':round(counts.get(key,0)*100/total) if total else 0,'key':key} for key,label in Lead.Status.choices]
    sources=[{'label':label,'count':source_counts.get(key,0),'pct':round(source_counts.get(key,0)*100/total) if total else 0} for key,label in Lead.Source.choices]
    context={'customer_count':Customer.objects.count(),'lead_count':total,'active_count':active.count(),'won_count':won_count,'won_value':won.aggregate(total=Sum('value'))['total'] or Decimal('0'),'pipeline_value':active.aggregate(total=Sum('value'))['total'] or Decimal('0'),'win_rate':round(100*won_count/(won_count+lost),1) if won_count+lost else 0,'overdue_count':Task.objects.filter(status=Task.Status.OPEN,due_date__lt=today).count(),'stages':stages,'sources':sources,'recent_leads':base_queryset('leads')[:5],'upcoming':base_queryset('tasks').filter(status=Task.Status.OPEN)[:5],'today':today,'active_nav':'dashboard'}
    return render(request,'crm/dashboard.html',context)

@login_required
def records(request,kind):
    _,_,singular,_=module_config(kind)
    qs,q,status,choices=filtered_queryset(request,kind)
    page=Paginator(qs,10).get_page(request.GET.get('page'))
    return render(request,'crm/records.html',{'kind':kind,'singular':singular,'page_obj':page,'q':q,'status':status,'choices':choices,'active_nav':kind,'today':timezone.localdate()})

@login_required
def edit(request,kind,pk=None):
    model,form_class,singular,_=module_config(kind)
    obj=get_object_or_404(model,pk=pk) if pk is not None else None
    form=form_class(request.POST if request.method=='POST' else None,instance=obj)
    if request.method=='POST' and form.is_valid():
        form.save()
        messages.success(request,f'{singular} saved successfully.')
        return redirect('records',kind=kind)
    return render(request,'crm/form.html',{'form':form,'kind':kind,'singular':singular,'obj':obj,'active_nav':kind})

@login_required
def detail(request,kind,pk):
    _,_,singular,_=module_config(kind)
    obj=get_object_or_404(base_queryset(kind),pk=pk)
    return render(request,'crm/detail.html',{'obj':obj,'kind':kind,'singular':singular,'active_nav':kind})

@login_required
def delete(request,kind,pk):
    model,_,singular,_=module_config(kind)
    obj=get_object_or_404(model,pk=pk)
    if request.method=='POST':
        try:
            obj.delete()
            messages.success(request,f'{singular} deleted.')
        except ProtectedError:
            messages.error(request,'This record has linked records. Remove or reassign them before deleting.')
        return redirect('records',kind=kind)
    return render(request,'crm/delete.html',{'obj':obj,'kind':kind,'singular':singular,'active_nav':kind})

@login_required
@require_POST
def complete_task(request,pk):
    task=get_object_or_404(Task,pk=pk)
    task.status=Task.Status.DONE
    task.save(update_fields=['status'])
    messages.success(request,'Follow-up task completed.')
    return redirect('records',kind='tasks')

# Prefix spreadsheet formula characters so user-entered values cannot execute as formulas.
def safe_cell(value):
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
        return "'"+value
    return value

@login_required
def export_leads(request):
    qs,_,_,_=filtered_queryset(request,'leads')
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']='attachment; filename="skyline_leads.csv"'
    response.write('\ufeff')
    writer=csv.writer(response)
    writer.writerow(['Lead','Customer','Company','Source','Status','Estimated value (INR)','Created date'])
    for lead in qs:
        writer.writerow([safe_cell(v) for v in [lead.title,lead.customer.name,lead.customer.company,lead.get_source_display(),lead.get_status_display(),lead.value,timezone.localtime(lead.created_at).date()]])
    return response


@login_required
@require_GET
def kanban(request):
    leads = list(base_queryset('leads'))

    stages = []

    for key, label in Lead.Status.choices:
        stage_leads = [
            lead for lead in leads
            if lead.status == key
        ]

        stages.append({
            'key': key,
            'label': label,
            'leads': stage_leads,
            'count': len(stage_leads),
            'total_value': sum(
                (lead.value for lead in stage_leads),
                Decimal('0')
            )
        })

    active_leads = [
        lead for lead in leads
        if lead.status not in [
            Lead.Status.WON,
            Lead.Status.LOST
        ]
    ]

    won_leads = [
        lead for lead in leads
        if lead.status == Lead.Status.WON
    ]

    context = {
        'stages': stages,
        'lead_count': len(leads),
        'active_count': len(active_leads),
        'active_value': sum(
            (lead.value for lead in active_leads),
            Decimal('0')
        ),
        'won_count': len(won_leads),
        'won_value': sum(
            (lead.value for lead in won_leads),
            Decimal('0')
        ),
        'choices': Lead.Status.choices,
        'active_nav': 'leads'
    }

    return render(request, 'crm/kanban.html', context)


@login_required
@require_POST
def update_lead_status(request, pk):
    new_status = request.POST.get('status', '')

    if new_status not in Lead.Status.values:
        return JsonResponse({
            'success': False,
            'message': 'Invalid sales stage.'
        }, status=400)

    try:
        lead = Lead.objects.get(pk=pk)

    except Lead.DoesNotExist:
        return JsonResponse({
            'success': False,
            'message': 'Sales lead not found.'
        }, status=404)

    if lead.status != new_status:
        lead.status = new_status

        lead.save(update_fields=[
            'status',
            'updated_at'
        ])

    return JsonResponse({
        'success': True,
        'message': 'Sales stage updated successfully.',
        'lead_id': lead.pk,
        'status': lead.status,
        'status_label': lead.get_status_display(),
        'updated_at': lead.updated_at.isoformat()
    })
