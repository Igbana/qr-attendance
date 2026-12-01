from django.core.validators import RegexValidator

nysc_validator = RegexValidator(
    regex=r'^[A-Z]{2}/\d{2}[A-Z]/\d{4}$',
    message='Enter a valid NYSC state code (e.g. TR/26B/1234).'
)