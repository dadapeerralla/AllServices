"""Registry of the platform's service verticals.

Centralising the service → booking/profile lookups keeps the analytics and
search code from hard-coding model names in many places.
"""

SERVICES = [
    {'key': 'drivers',      'label': 'Drivers',      'icon': '🚗', 'model': 'DriverBooking',      'provider_field': 'driver',      'profile_model': 'DriverProfile'},
    {'key': 'barbers',      'label': 'Barbers',      'icon': '✂️', 'model': 'BarberBooking',      'provider_field': 'barber',      'profile_model': 'BarberProfile'},
    {'key': 'carpenters',   'label': 'Carpenters',   'icon': '🪚', 'model': 'CarpenterBooking',   'provider_field': 'carpenter',   'profile_model': 'CarpenterProfile'},
    {'key': 'electricians', 'label': 'Electricians', 'icon': '⚡', 'model': 'ElectricianBooking', 'provider_field': 'electrician', 'profile_model': 'ElectricianProfile'},
    {'key': 'lawyers',      'label': 'Lawyers',      'icon': '⚖️', 'model': 'LegalConsultation',  'provider_field': 'lawyer',      'profile_model': 'LawyerProfile'},
    {'key': 'labourers',    'label': 'Labourers',    'icon': '🏗️', 'model': 'LabourBooking',      'provider_field': 'labourer',    'profile_model': 'LabourerProfile'},
]

SERVICE_BY_KEY = {s['key']: s for s in SERVICES}


def get_model(app_label, model_name):
    from django.apps import apps
    return apps.get_model(app_label, model_name)
