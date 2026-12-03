from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from api.common import api_view, json_body, validation_response

from .models import ConsultationAppointment, EventBooking


@csrf_exempt
@api_view("POST")
def event_booking(request):
    try:
        data = json_body(request)
        booking = EventBooking(
            name=data.get("name", ""),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            notes=data.get("notes", ""),
            event_name=data.get("event_name", ""),
            event_date=data.get("event_date", ""),
            location=data.get("location", ""),
            guest_count=data.get("guest_count", 0),
            event_type=data.get("event_type", ""),
        )
        booking.full_clean()
        booking.save()
        return JsonResponse({"reference": booking.reference, "status": booking.status}, status=201)
    except (ValidationError, ValueError, TypeError) as error:
        return validation_response(error if isinstance(error, ValidationError) else ValidationError(str(error)))


@csrf_exempt
@api_view("POST")
def consultation(request):
    try:
        data = json_body(request)
        starts_at = parse_datetime(str(data.get("starts_at", "")))
        if starts_at is None:
            raise ValidationError({"starts_at": ["Enter a valid ISO-8601 date and time."]})
        appointment = ConsultationAppointment(
            name=data.get("name", ""),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            notes=data.get("notes", ""),
            starts_at=starts_at,
            duration_minutes=data.get("duration_minutes", 30),
            topic=data.get("topic", ""),
        )
        appointment.full_clean()
        appointment.save()
        return JsonResponse({"reference": appointment.reference, "status": appointment.status}, status=201)
    except (ValidationError, ValueError, TypeError) as error:
        return validation_response(error if isinstance(error, ValidationError) else ValidationError(str(error)))

