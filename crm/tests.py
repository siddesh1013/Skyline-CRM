import csv
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Customer, Lead, Task


if (
    settings.DATABASES['default']['ENGINE'] != 'django.db.backends.sqlite3'
    or settings.DATABASES['default']['NAME'] != ':memory:'
    or settings.DATABASES['default'].get('TEST', {}).get('NAME') != ':memory:'
):
    raise ImproperlyConfigured('Run these tests with --settings=skyline.test_settings.')


class CRMTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'Skyline-test-only-7642!'
        cls.user = get_user_model().objects.create_user(
            username='crm_test_user', password=cls.password
        )
        cls.customer = Customer.objects.create(
            name='Asha Test', company='Alpha Studio', email='asha@example.com', city='Pune'
        )
        cls.other_customer = Customer.objects.create(
            name='Rohan Test', company='Beta Studio', email='rohan@example.com'
        )
        cls.lead = Lead.objects.create(
            title='Website redesign', customer=cls.customer,
            source=Lead.Source.WEBSITE, status=Lead.Status.NEW, value=Decimal('1000.00')
        )
        cls.won = Lead.objects.create(
            title='Analytics dashboard', customer=cls.customer,
            source=Lead.Source.REFERRAL, status=Lead.Status.WON, value=Decimal('2500.00')
        )
        cls.lost = Lead.objects.create(
            title='Mobile application', customer=cls.other_customer,
            source=Lead.Source.EMAIL, status=Lead.Status.LOST, value=Decimal('500.00')
        )
        cls.task = Task.objects.create(
            title='Call Asha', lead=cls.lead,
            due_date=timezone.localdate() - timedelta(days=1), priority=Task.Priority.HIGH
        )
        cls.done_task = Task.objects.create(
            title='Send proposal', lead=cls.won,
            due_date=timezone.localdate() - timedelta(days=2), status=Task.Status.DONE
        )

    def setUp(self):
        self.client.force_login(self.user)

    def customer_data(self, **changes):
        data = {'name': 'New Customer', 'company': 'Test Company',
                'email': 'new@example.com', 'phone': '', 'city': 'Pune', 'notes': ''}
        data.update(changes)
        return data

    def lead_data(self, **changes):
        data = {'title': 'New Opportunity', 'customer': self.customer.pk,
                'source': Lead.Source.WEBSITE, 'status': Lead.Status.NEW,
                'value': '1200.50', 'notes': ''}
        data.update(changes)
        return data

    def task_data(self, **changes):
        data = {'title': 'New Follow-up', 'lead': self.lead.pk,
                'due_date': timezone.localdate().isoformat(),
                'priority': Task.Priority.MEDIUM, 'status': Task.Status.OPEN, 'notes': ''}
        data.update(changes)
        return data


class AuthenticationTests(CRMTestCase):
    def test_anonymous_read_requests_redirect(self):
        self.client.logout()
        urls = [reverse('dashboard'), reverse('kanban'), reverse('export_leads')]
        for kind, obj in [('customers', self.customer), ('leads', self.lead), ('tasks', self.task)]:
            urls.extend([reverse('records', args=[kind]), reverse('create', args=[kind]),
                         reverse('detail', args=[kind, obj.pk]), reverse('edit', args=[kind, obj.pk]),
                         reverse('delete', args=[kind, obj.pk])])
        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), reverse('login') + '?next=' + url,
                                     fetch_redirect_response=False)

    def test_anonymous_mutations_are_blocked(self):
        self.client.logout()
        cases = [
            (reverse('create', args=['customers']), self.customer_data()),
            (reverse('edit', args=['customers', self.customer.pk]), self.customer_data()),
            (reverse('delete', args=['customers', self.customer.pk]), {}),
            (reverse('update_lead_status', args=[self.lead.pk]), {'status': Lead.Status.WON}),
            (reverse('complete_task', args=[self.task.pk]), {}),
        ]
        for url, data in cases:
            with self.subTest(url=url):
                self.assertRedirects(self.client.post(url, data), reverse('login') + '?next=' + url,
                                     fetch_redirect_response=False)
        self.customer.refresh_from_db()
        self.lead.refresh_from_db()
        self.task.refresh_from_db()
        self.assertEqual(Customer.objects.count(), 2)
        self.assertEqual(self.customer.name, 'Asha Test')
        self.assertEqual(self.lead.status, Lead.Status.NEW)
        self.assertEqual(self.task.status, Task.Status.OPEN)

    def test_invalid_login_is_rejected(self):
        self.client.logout()
        response = self.client.post(reverse('login'), {'username': self.user.username,
                                                        'password': 'incorrect-password'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_valid_login_and_logout(self):
        self.client.logout()
        response = self.client.post(reverse('login'), {'username': self.user.username,
                                                        'password': self.password})
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.get(reverse('dashboard')), reverse('login') + '?next=/',
                             fetch_redirect_response=False)

    def test_csrf_missing_token_blocks_mutations(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        cases = [
            (reverse('create', args=['customers']), self.customer_data()),
            (reverse('edit', args=['customers', self.other_customer.pk]), self.customer_data()),
            (reverse('delete', args=['tasks', self.task.pk]), {}),
            (reverse('complete_task', args=[self.task.pk]), {}),
            (reverse('update_lead_status', args=[self.lead.pk]), {'status': Lead.Status.WON}),
        ]
        for url, data in cases:
            with self.subTest(url=url):
                self.assertEqual(client.post(url, data).status_code, 403)
        self.assertEqual(Customer.objects.count(), 2)
        self.other_customer.refresh_from_db()
        self.task.refresh_from_db()
        self.lead.refresh_from_db()
        self.assertEqual(self.other_customer.name, 'Rohan Test')
        self.assertEqual(self.task.status, Task.Status.OPEN)
        self.assertEqual(self.lead.status, Lead.Status.NEW)

    def test_csrf_valid_token_allows_kanban_update(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.get(reverse('create', args=['customers'])).status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = client.post(reverse('update_lead_status', args=[self.lead.pk]),
                               {'status': Lead.Status.CONTACTED}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.CONTACTED)


class RecordTests(CRMTestCase):
    def test_record_pages_and_details(self):
        for kind, obj in [('customers', self.customer), ('leads', self.lead), ('tasks', self.task)]:
            with self.subTest(kind=kind):
                response = self.client.get(reverse('records', args=[kind]))
                self.assertEqual(response.status_code, 200)
                self.assertIn(obj, response.context['page_obj'].object_list)
                response = self.client.get(reverse('detail', args=[kind, obj.pk]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['obj'], obj)

    def test_customer_create_edit_delete(self):
        self.assertRedirects(self.client.post(reverse('create', args=['customers']), self.customer_data()),
                             reverse('records', args=['customers']), fetch_redirect_response=False)
        obj = Customer.objects.get(email='new@example.com')
        self.assertRedirects(self.client.post(reverse('edit', args=['customers', obj.pk]),
                                             self.customer_data(name='Updated Customer')),
                             reverse('records', args=['customers']), fetch_redirect_response=False)
        obj.refresh_from_db()
        self.assertEqual(obj.name, 'Updated Customer')
        self.assertRedirects(self.client.post(reverse('delete', args=['customers', obj.pk])),
                             reverse('records', args=['customers']), fetch_redirect_response=False)
        self.assertFalse(Customer.objects.filter(pk=obj.pk).exists())

    def test_lead_create_edit_delete(self):
        self.assertRedirects(self.client.post(reverse('create', args=['leads']), self.lead_data()),
                             reverse('records', args=['leads']), fetch_redirect_response=False)
        obj = Lead.objects.get(title='New Opportunity')
        self.assertEqual(obj.value, Decimal('1200.50'))
        self.assertRedirects(self.client.post(reverse('edit', args=['leads', obj.pk]),
                                             self.lead_data(status=Lead.Status.QUALIFIED, value='1500.75')),
                             reverse('records', args=['leads']), fetch_redirect_response=False)
        obj.refresh_from_db()
        self.assertEqual(obj.status, Lead.Status.QUALIFIED)
        self.assertEqual(obj.value, Decimal('1500.75'))
        self.assertRedirects(self.client.post(reverse('delete', args=['leads', obj.pk])),
                             reverse('records', args=['leads']), fetch_redirect_response=False)
        self.assertFalse(Lead.objects.filter(pk=obj.pk).exists())

    def test_task_create_edit_delete(self):
        self.assertRedirects(self.client.post(reverse('create', args=['tasks']), self.task_data()),
                             reverse('records', args=['tasks']), fetch_redirect_response=False)
        obj = Task.objects.get(title='New Follow-up')
        self.assertRedirects(self.client.post(reverse('edit', args=['tasks', obj.pk]),
                                             self.task_data(priority=Task.Priority.HIGH)),
                             reverse('records', args=['tasks']), fetch_redirect_response=False)
        obj.refresh_from_db()
        self.assertEqual(obj.priority, Task.Priority.HIGH)
        self.assertRedirects(self.client.post(reverse('delete', args=['tasks', obj.pk])),
                             reverse('records', args=['tasks']), fetch_redirect_response=False)
        self.assertFalse(Task.objects.filter(pk=obj.pk).exists())

    def test_invalid_customer_form(self):
        for data, field in [(self.customer_data(name=''), 'name'),
                            (self.customer_data(email='not-an-email'), 'email'),
                            (self.customer_data(email=self.customer.email), 'email')]:
            with self.subTest(field=field):
                response = self.client.post(reverse('create', args=['customers']), data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['form'].errors)
        self.assertEqual(Customer.objects.count(), 2)

    def test_invalid_lead_form(self):
        for data, field in [(self.lead_data(value='-1'), 'value'),
                            (self.lead_data(status='invalid'), 'status'),
                            (self.lead_data(customer=999999), 'customer')]:
            with self.subTest(field=field):
                response = self.client.post(reverse('create', args=['leads']), data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['form'].errors)
        self.assertEqual(Lead.objects.count(), 3)

    def test_invalid_task_form(self):
        for data, field in [(self.task_data(due_date='not-a-date'), 'due_date'),
                            (self.task_data(priority='urgent'), 'priority'),
                            (self.task_data(lead=999999), 'lead')]:
            with self.subTest(field=field):
                response = self.client.post(reverse('create', args=['tasks']), data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['form'].errors)
        self.assertEqual(Task.objects.count(), 2)

    def test_missing_records_and_unknown_module(self):
        self.assertEqual(self.client.get(reverse('records', args=['unknown'])).status_code, 404)
        for kind in ['customers', 'leads', 'tasks']:
            for action in ['detail', 'edit', 'delete']:
                with self.subTest(kind=kind, action=action):
                    self.assertEqual(self.client.get(reverse(action, args=[kind, 999999])).status_code, 404)

    def test_get_delete_does_not_delete(self):
        response = self.client.get(reverse('delete', args=['tasks', self.task.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_linked_customer_and_lead_are_protected(self):
        for kind, obj in [('customers', self.customer), ('leads', self.lead)]:
            with self.subTest(kind=kind):
                self.assertRedirects(self.client.post(reverse('delete', args=[kind, obj.pk])),
                                     reverse('records', args=[kind]), fetch_redirect_response=False)
                self.assertTrue(type(obj).objects.filter(pk=obj.pk).exists())
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_complete_task_requires_post_and_persists(self):
        url = reverse('complete_task', args=[self.task.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.OPEN)
        self.assertRedirects(self.client.post(url), reverse('records', args=['tasks']),
                             fetch_redirect_response=False)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.DONE)

    def test_search_across_related_records(self):
        for kind, query, expected in [('customers', ' alpha ', [self.customer]),
                                      ('leads', 'ASHA', [self.won, self.lead]),
                                      ('tasks', 'website redesign', [self.task])]:
            with self.subTest(kind=kind):
                response = self.client.get(reverse('records', args=[kind]), {'q': query})
                self.assertEqual(response.status_code, 200)
                self.assertCountEqual(response.context['page_obj'].object_list, expected)

    def test_search_empty_result(self):
        response = self.client.get(reverse('records', args=['customers']), {'q': 'no-match-123'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].paginator.count, 0)

    def test_status_filter_and_invalid_filter(self):
        for kind, status, expected in [('leads', Lead.Status.WON, [self.won]),
                                       ('tasks', Task.Status.DONE, [self.done_task])]:
            with self.subTest(kind=kind):
                response = self.client.get(reverse('records', args=[kind]), {'status': status})
                self.assertEqual(response.status_code, 200)
                self.assertCountEqual(response.context['page_obj'].object_list, expected)
        response = self.client.get(reverse('records', args=['leads']), {'status': 'invalid'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['status'], '')
        self.assertEqual(response.context['page_obj'].paginator.count, 3)

    def test_pagination(self):
        Customer.objects.bulk_create([Customer(name=f'Extra {i}', email=f'extra{i}@example.com')
                                      for i in range(10)])
        url = reverse('records', args=['customers'])
        first = self.client.get(url).context['page_obj']
        second = self.client.get(url, {'page': 2}).context['page_obj']
        self.assertEqual(first.paginator.count, 12)
        self.assertEqual(len(first.object_list), 10)
        self.assertEqual(len(second.object_list), 2)
        self.assertFalse(set(first.object_list) & set(second.object_list))
        self.assertEqual(self.client.get(url, {'page': 'invalid'}).context['page_obj'].number, 1)


class PipelineAndExportTests(CRMTestCase):
    def test_dashboard_metrics(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        expected = {'customer_count': 2, 'lead_count': 3, 'active_count': 1,
                    'won_count': 1, 'won_value': Decimal('2500.00'),
                    'pipeline_value': Decimal('1000.00'), 'win_rate': 50.0, 'overdue_count': 1}
        for key, value in expected.items():
            with self.subTest(metric=key):
                self.assertEqual(response.context[key], value)
        self.assertEqual(sum(stage['count'] for stage in response.context['stages']), 3)
        self.assertEqual(sum(source['count'] for source in response.context['sources']), 3)

    def test_empty_dashboard(self):
        Task.objects.all().delete()
        Lead.objects.all().delete()
        Customer.objects.all().delete()
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)
        for key in ['customer_count', 'lead_count', 'active_count', 'won_count', 'won_value',
                    'pipeline_value', 'win_rate', 'overdue_count']:
            self.assertEqual(response.context[key], 0)

    def test_kanban_totals(self):
        response = self.client.get(reverse('kanban'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['lead_count'], 3)
        self.assertEqual(response.context['active_count'], 1)
        self.assertEqual(response.context['active_value'], Decimal('1000.00'))
        self.assertEqual(response.context['won_count'], 1)
        self.assertEqual(response.context['won_value'], Decimal('2500.00'))
        stages = {stage['key']: stage for stage in response.context['stages']}
        self.assertEqual(set(stages), set(Lead.Status.values))
        self.assertEqual(stages[Lead.Status.NEW]['count'], 1)
        self.assertEqual(stages[Lead.Status.WON]['total_value'], Decimal('2500.00'))
        self.assertEqual(stages[Lead.Status.PROPOSAL]['count'], 0)
        self.assertEqual(self.client.post(reverse('kanban')).status_code, 405)

    def test_kanban_update_persists_and_changes_metrics(self):
        url = reverse('update_lead_status', args=[self.lead.pk])
        response = self.client.post(url, {'status': Lead.Status.WON})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        self.assertEqual(response.json()['lead_id'], self.lead.pk)
        self.assertEqual(response.json()['status'], Lead.Status.WON)
        self.assertEqual(response.json()['status_label'], 'Won')
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.WON)
        board = self.client.get(reverse('kanban')).context
        dashboard = self.client.get(reverse('dashboard')).context
        self.assertEqual(board['won_value'], Decimal('3500.00'))
        self.assertEqual(board['active_count'], 0)
        self.assertEqual(dashboard['won_value'], Decimal('3500.00'))
        self.assertEqual(dashboard['win_rate'], 66.7)

    def test_kanban_invalid_status_and_missing_lead(self):
        url = reverse('update_lead_status', args=[self.lead.pk])
        for data in [{}, {'status': 'invalid'}]:
            response = self.client.post(url, data)
            self.assertEqual(response.status_code, 400)
            self.assertFalse(response.json()['success'])
        response = self.client.post(reverse('update_lead_status', args=[999999]),
                                    {'status': Lead.Status.WON})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()['success'])
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.NEW)

    def test_kanban_update_requires_post(self):
        response = self.client.get(reverse('update_lead_status', args=[self.lead.pk]),
                                   {'status': Lead.Status.WON})
        self.assertEqual(response.status_code, 405)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, Lead.Status.NEW)

    def test_csv_export_respects_search_and_status(self):
        response = self.client.get(reverse('export_leads'), {'q': 'asha', 'status': Lead.Status.WON})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response['Content-Type'].startswith('text/csv'))
        self.assertIn('skyline_leads.csv', response['Content-Disposition'])
        rows = list(csv.reader(StringIO(response.content.decode('utf-8-sig'))))
        self.assertEqual(rows[0], ['Lead', 'Customer', 'Company', 'Source', 'Status',
                                   'Estimated value (INR)', 'Created date'])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][:6], [self.won.title, self.customer.name, self.customer.company,
                                       'Referral', 'Won', '2500.00'])

    def test_csv_export_escapes_formula_prefixes(self):
        for i, prefix in enumerate(['=', '+', '-', '@', '  =']):
            Lead.objects.create(title=f'{prefix}sample{i}', customer=self.customer, value=0)
        response = self.client.get(reverse('export_leads'))
        rows = list(csv.reader(StringIO(response.content.decode('utf-8-sig'))))
        titles = {row[0] for row in rows[1:]}
        for i, prefix in enumerate(['=', '+', '-', '@', '  =']):
            self.assertIn(f"'{prefix}sample{i}", titles)
