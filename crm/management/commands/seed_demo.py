"""Add fictional CRM records without deleting or overwriting existing data."""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from crm.models import Customer, Lead, Task


CUSTOMERS = [
    ('Aarav Mehta', 'BluePeak Digital', 'Pune'),
    ('Ananya Rao', 'GreenBridge Retail', 'Mumbai'),
    ('Rohan Patil', 'CedarWorks Studio', 'Kolhapur'),
    ('Isha Shah', 'UrbanNest Interiors', 'Ahmedabad'),
    ('Kabir Joshi', 'CloudTrail Logistics', 'Pune'),
    ('Meera Nair', 'BrightLeaf Education', 'Bengaluru'),
    ('Arjun Desai', 'NorthStar Foods', 'Nashik'),
    ('Diya Kulkarni', 'Riverstone Wellness', 'Nagpur'),
    ('Vikram Singh', 'SilverLine Services', 'Delhi'),
    ('Sneha Iyer', 'Oakline Media', 'Chennai'),
    ('Aditya Pawar', 'PixelForge Design', 'Pune'),
    ('Priya Menon', 'Suncrest Consulting', 'Kochi'),
    ('Neel Gupta', 'HorizonPoint Retail', 'Hyderabad'),
    ('Kavya Bhat', 'MapleGrid Systems', 'Bengaluru'),
    ('Dev Malhotra', 'SummitArc Solutions', 'Mumbai'),
]

# Service, estimated deal value (INR), status, acquisition source.
LEADS = [
    ('Business website', 65000, 'won', 'website'),
    ('Inventory dashboard', 85000, 'proposal', 'referral'),
    ('Portfolio website', 35000, 'contacted', 'social'),
    ('E-commerce integration', 120000, 'qualified', 'website'),
    ('Shipment tracking portal', 180000, 'lost', 'email'),
    ('Student management portal', 95000, 'won', 'referral'),
    ('Sales reporting dashboard', 60000, 'new', 'email'),
    ('Appointment booking system', 75000, 'proposal', 'website'),
    ('Customer support automation', 110000, 'won', 'referral'),
    ('Marketing analytics report', 45000, 'lost', 'social'),
    ('Website redesign', 55000, 'qualified', 'website'),
    ('Client onboarding portal', 90000, 'contacted', 'email'),
    ('Product catalogue platform', 105000, 'new', 'other'),
    ('Data reporting automation', 140000, 'won', 'referral'),
    ('CRM implementation', 160000, 'proposal', 'website'),
    ('Maintenance and support', 24000, 'won', 'referral'),
    ('Customer analytics setup', 50000, 'qualified', 'email'),
    ('Search optimisation audit', 20000, 'lost', 'social'),
    ('Payment workflow integration', 80000, 'contacted', 'website'),
    ('Delivery reporting dashboard', 70000, 'new', 'other'),
    ('Learning analytics dashboard', 65000, 'proposal', 'referral'),
    ('Monthly reporting package', 30000, 'won', 'email'),
    ('Customer feedback portal', 42000, 'qualified', 'website'),
    ('Support ticket dashboard', 58000, 'lost', 'referral'),
]


class Command(BaseCommand):
    help = 'Create 15 fictional customers, 24 sales leads and 36 follow-ups.'

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        customers = []
        leads = []
        counts = {'customers': 0, 'leads': 0, 'tasks': 0}

        for i, (name, company, city) in enumerate(CUSTOMERS, 1):
            customer, created = Customer.objects.get_or_create(
                email=f'skyline.demo{i:02d}@example.com',
                defaults={'name': name, 'company': company, 'city': city,
                          'notes': 'Fictional demonstration customer.'},
            )
            customers.append(customer)
            counts['customers'] += int(created)

        for i, (title, value, status, source) in enumerate(LEADS):
            lead, created = Lead.objects.get_or_create(
                customer=customers[i % len(customers)],
                title=f'Demo: {title}',
                defaults={'value': Decimal(value), 'status': status,
                          'source': source, 'notes': 'Fictional sales opportunity.'},
            )
            leads.append(lead)
            counts['leads'] += int(created)

        next_steps = {
            'new': 'Arrange introductory call',
            'contacted': 'Confirm business requirements',
            'qualified': 'Prepare solution estimate',
            'proposal': 'Review proposal with client',
            'won': 'Confirm project handover',
            'lost': 'Record closing feedback',
        }
        for i, lead in enumerate(leads):
            closed = lead.status in ('won', 'lost')
            task, created = Task.objects.get_or_create(
                lead=lead, title='Demo: ' + next_steps.get(lead.status, 'Review lead'),
                defaults={'due_date': today + timedelta(days=(i % 11) - 5),
                          'priority': ('high', 'medium', 'low')[i % 3],
                          'status': 'done' if closed else 'open',
                          'notes': 'Fictional demonstration follow-up.'},
            )
            counts['tasks'] += int(created)
            if i < 12:
                task, created = Task.objects.get_or_create(
                    lead=lead, title='Demo: Initial requirements discussion',
                    defaults={'due_date': today - timedelta(days=7 + i % 4),
                              'priority': 'medium', 'status': 'done',
                              'notes': 'Fictional completed follow-up.'},
                )
                counts['tasks'] += int(created)

        self.stdout.write(self.style.SUCCESS(
            f"Demo data added: {counts['customers']} customers, "
            f"{counts['leads']} leads, {counts['tasks']} follow-ups."
        ))
