from django.core.management.base import BaseCommand

from blood_requests.sample_data import DEMO_PASSWORD, DEMO_USERS, load_demo_data


class Command(BaseCommand):
    help = 'Create the six demo accounts from the prototype with requests, chats and history.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true',
                            help='Delete the demo accounts (and everything they own) and recreate them.')

    def handle(self, *args, **opts):
        load_demo_data(reset=opts['reset'], stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS('Demo data ready. Log in with any of:'))
        for u in DEMO_USERS:
            self.stdout.write(f"  {u['email']:<26} {DEMO_PASSWORD}   ({u.get('role', 'user')})")
