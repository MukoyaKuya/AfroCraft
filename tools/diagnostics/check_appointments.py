
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()
from bookings.models import Appointment

# Get the last few appointments
latest_apts = Appointment.objects.all().order_by('-id')[:5]
print("Latest 5 Appointments:")
for apt in latest_apts:
    print(f"ID: {apt.id} | Client: {apt.client.username} | Status: {apt.status}")

# Check specifically 41 again just to be double sure
exists_41 = Appointment.objects.filter(id=41).exists()
print(f"\nAppointment 41 exists: {exists_41}")
