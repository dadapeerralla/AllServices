"""Admin analytics for the All Services platform.

Aggregates data across the 6 service verticals and the payments ledger into a
single overview document used by the staff-only dashboard.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from payments.models import Payment

from .services import SERVICES, get_model

User = get_user_model()


def _booking_models():
    """Yield (service_meta, model) for each vertical that is installed."""
    for meta in SERVICES:
        try:
            yield meta, get_model(meta['key'], meta['model'])
        except LookupError:
            continue


class PlatformOverviewView(APIView):
    """Staff-only KPIs, revenue trends, per-service breakdown and top providers."""

    permission_classes = [IsAdminUser]

    @extend_schema(responses={200: OpenApiResponse(description='Platform overview metrics')},
                   summary='Platform-wide analytics overview (staff only)')
    def get(self, request):
        now = timezone.now()
        paid = Payment.objects.filter(status='paid')

        revenue = paid.aggregate(
            gross=Sum('amount'),
            fees=Sum('platform_fee'),
            payouts=Sum('provider_payout'),
        )
        gross = revenue['gross'] or Decimal('0')
        fees = revenue['fees'] or Decimal('0')
        payouts = revenue['payouts'] or Decimal('0')

        # ── Users ────────────────────────────────────────────────────
        users = User.objects.aggregate(
            total=Count('id'),
            consumers=Count('id', filter=Q(user_type='consumer')),
            providers=Count('id', filter=Q(user_type='provider')),
        )

        # ── Bookings by status & service ─────────────────────────────
        status_counts = {}
        by_service = []
        total_bookings = 0
        completed_bookings = 0
        cancelled_bookings = 0
        pending_bookings = 0

        for meta, model in _booking_models():
            agg = model.objects.aggregate(total=Count('id'))
            svc_total = agg['total'] or 0
            total_bookings += svc_total

            rows = model.objects.values('status').annotate(n=Count('id'))
            svc_status = {r['status']: r['n'] for r in rows}
            for st, n in svc_status.items():
                status_counts[st] = status_counts.get(st, 0) + n
            completed_bookings += svc_status.get('completed', 0)
            cancelled_bookings += svc_status.get('cancelled', 0)
            pending_bookings += svc_status.get('pending', 0)

            # Revenue attributed to this vertical via payments.
            svc_revenue = (
                Payment.objects.filter(status='paid', content_type__app_label=meta['key'])
                .aggregate(s=Sum('amount'))['s'] or Decimal('0')
            )
            by_service.append({
                'key': meta['key'],
                'label': meta['label'],
                'icon': meta['icon'],
                'bookings': svc_total,
                'completed': svc_status.get('completed', 0),
                'cancelled': svc_status.get('cancelled', 0),
                'revenue': float(svc_revenue),
            })

        by_service.sort(key=lambda x: x['revenue'], reverse=True)

        # ── Revenue trend (last 6 months) ────────────────────────────
        start = (now.replace(day=1) - timedelta(days=180)).replace(day=1)
        trend_rows = (
            paid.filter(paid_at__gte=start)
            .annotate(month=TruncMonth('paid_at'))
            .values('month')
            .annotate(gross=Sum('amount'), fees=Sum('platform_fee'), payouts=Sum('provider_payout'), n=Count('id'))
            .order_by('month')
        )
        trend = [{
            'month': r['month'].strftime('%b %Y') if r['month'] else '',
            'revenue': float(r['gross'] or 0),
            'fees': float(r['fees'] or 0),
            'payouts': float(r['payouts'] or 0),
            'payments': r['n'],
        } for r in trend_rows]

        # ── Top providers by earnings ────────────────────────────────
        top = {}
        for p in paid.select_related('provider'):
            provider = p.provider
            if provider is None:
                continue
            row = top.setdefault(provider.pk, {
                'id': provider.pk,
                'name': provider.get_full_name() or provider.username,
                'service': provider.get_service_type_display() if provider.service_type else '',
                'jobs': 0,
                'earned': 0.0,
            })
            row['jobs'] += 1
            row['earned'] += float(p.provider_payout or 0)
        top_providers = sorted(top.values(), key=lambda x: x['earned'], reverse=True)[:5]

        # ── Recent payments ─────────────────────────────────────────
        recent = []
        for p in Payment.objects.select_related('consumer').order_by('-created_at')[:10]:
            recent.append({
                'id': p.pk,
                'invoice_number': p.invoice_number,
                'consumer': p.consumer.get_full_name() or p.consumer.username,
                'amount': float(p.amount),
                'status': p.status,
                'method': p.get_method_display(),
                'created_at': p.created_at,
            })

        # ── Rating across the platform ──────────────────────────────
        rating_agg = []
        review_total = 0
        rating_sum = Decimal('0')
        for meta in SERVICES:
            try:
                review_model = get_model(meta['key'], _review_name(meta))
            except LookupError:
                continue
            agg = review_model.objects.aggregate(avg=Avg('rating'), n=Count('id'))
            if agg['n']:
                review_total += agg['n']
                rating_sum += (agg['avg'] or 0) * agg['n']
                rating_agg.append({'key': meta['key'], 'label': meta['label'], 'avg': round(float(agg['avg']), 2), 'count': agg['n']})
        avg_rating = round(float(rating_sum / review_total), 2) if review_total else 0.0

        return Response({
            'generated_at': now,
            'kpis': {
                'gross_revenue': float(gross),
                'platform_revenue': float(fees),
                'provider_payouts': float(payouts),
                'total_payments': paid.count(),
                'pending_payments': Payment.objects.filter(status='pending').count(),
                'refunded_payments': Payment.objects.filter(status='refunded').count(),
                'total_bookings': total_bookings,
                'completed_bookings': completed_bookings,
                'cancelled_bookings': cancelled_bookings,
                'pending_bookings': pending_bookings,
                'total_users': users['total'] or 0,
                'consumers': users['consumers'] or 0,
                'providers': users['providers'] or 0,
                'avg_rating': avg_rating,
                'total_reviews': review_total,
            },
            'bookings_by_status': [{'status': k, 'count': v} for k, v in status_counts.items()],
            'bookings_by_service': by_service,
            'revenue_trend': trend,
            'top_providers': top_providers,
            'reviews_by_service': rating_agg,
            'recent_payments': recent,
        })


def _review_name(meta):
    return {
        'drivers': 'DriverReview',
        'barbers': 'BarberReview',
        'carpenters': 'CarpenterReview',
        'electricians': 'ElectricianReview',
        'lawyers': 'LegalReview',
        'labourers': 'LabourReview',
    }[meta['key']]
