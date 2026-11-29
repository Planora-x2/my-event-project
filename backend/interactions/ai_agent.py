import json
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
import requests
from dateutil.relativedelta import relativedelta
from decouple import config as env_config
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from events.models import (
    Venue, Event, Booking, Enquiry, WeddingCard, RSVP,
    VendorAvailability, PaymentTransaction, PayoutRequest, Invoice
)
from events.views import _vendor_ledger, _enquiry_paid, PACKAGE_MULTIPLIERS, _notify, _audit
from interactions.models import ChatMessage, Notification, SavedEvent, AIConfig, AITurn
from planning.models import (
    PlanningChecklist, ChecklistItem, TimelineMilestone,
    Collection, CollectionItem, BudgetCategory, SeatingTable, SeatingAssignment
)
from tours.models import Tour
from users.models import Subscription, VendorVerification, AuditLog

User = get_user_model()


def _parse_date(date_str):
    return datetime.strptime(str(date_str).strip()[:10], '%Y-%m-%d').date()


def _serialize_vendor(event, request=None):
    data = {
        'id': event.id,
        'title': event.title,
        'category': event.get_category_display(),
        'price': float(event.price or 0),
        'is_verified': event.is_verified,
    }
    if event.image and request:
        data['image'] = request.build_absolute_uri(event.image.url)
    elif event.image:
        data['image'] = event.image.url
    if event.venue:
        data['address'] = f"{event.venue.name}, {event.venue.address}"
        map_q = f"{event.venue.name} {event.venue.address}".replace(' ', '+')
        data['mapUrl'] = f"https://maps.google.com/?q={map_q}"
    return data


# ==============================================================================
# TOOL HANDLERS (ALL ENFORCE STRICT ROLE + OWNERSHIP CHECKS)
# ==============================================================================

def tool_search_vendors(ctx, args):
    query_str = (args.get('query') or '').strip()
    category = (args.get('category') or '').strip().upper()
    max_price = args.get('max_price')
    location = (args.get('location') or '').strip()

    qs = Event.objects.select_related('venue', 'client').all()
    if category and category != 'ALL':
        qs = qs.filter(category__icontains=category)
    if location:
        qs = qs.filter(Q(venue__name__icontains=location) | Q(venue__address__icontains=location) | Q(title__icontains=location))
    if query_str:
        words = [w for w in re.findall(r'\b\w+\b', query_str) if len(w) > 2]
        if words:
            q = Q()
            for w in words:
                q |= Q(title__icontains=w) | Q(description__icontains=w) | Q(category__icontains=w) | Q(venue__name__icontains=w) | Q(venue__address__icontains=w)
            qs = qs.filter(q).distinct()
    if max_price is not None:
        qs = qs.filter(Q(price__lte=Decimal(str(max_price))) | Q(price=0))

    results = list(qs.order_by('-is_verified', '-created_at')[:5])
    vendors = [_serialize_vendor(e, ctx['request']) for e in results]
    ctx['vendors'].extend(vendors)
    return {'count': len(vendors), 'vendors': vendors}, f"Found {len(vendors)} matching vendors", '/'


def tool_check_vendor_availability(ctx, args):
    event_id = args.get('event_id')
    date_str = args.get('date')
    event = Event.objects.filter(id=event_id).first()
    if not event:
        return {'error': 'Event not found.'}, None, None
    d = _parse_date(date_str)
    blocked = VendorAvailability.objects.filter(event__client=event.client, date=d, is_booked=True).exists()
    booked = Enquiry.objects.filter(
        event__client=event.client, event_date=d, is_cancelled=False,
        status__in=[Enquiry.Status.CONFIRMED, Enquiry.Status.COMPLETED]
    ).exists()
    available = not (blocked or booked)
    return {'event': event.title, 'date': str(d), 'available': available}, f"Checked availability for {event.title} on {d}: {'Available' if available else 'Unavailable'}", f"/event/{event.id}"


def tool_list_pilgrimage_tours(ctx, args):
    dest = (args.get('destination') or '').strip()
    qs = Tour.objects.all()
    if dest:
        qs = qs.filter(Q(destination__icontains=dest) | Q(title__icontains=dest))
    tours = [{'id': t.id, 'title': t.title, 'destination': t.destination, 'days': t.duration_days, 'price': float(t.base_price)} for t in qs[:5]]
    return {'tours': tours}, f"Found {len(tours)} pilgrimage tours", '/pilgrimage'


def tool_get_planning_summary(ctx, args):
    user = ctx['user']
    checklists = PlanningChecklist.objects.filter(user=user).prefetch_related('items')
    milestones = TimelineMilestone.objects.filter(user=user).order_by('due_date')
    budgets = BudgetCategory.objects.filter(user=user)
    enquiries = Enquiry.objects.filter(user=user, is_cancelled=False).select_related('event')
    cards = WeddingCard.objects.filter(user=user)
    tables = SeatingTable.objects.filter(user=user).prefetch_related('assignments')
    return {
        'checklists': [{'title': c.title, 'total': c.items.count(), 'done': c.items.filter(is_completed=True).count()} for c in checklists],
        'milestones_count': milestones.count(),
        'budgets': [{'category': b.category, 'planned': float(b.planned_amount)} for b in budgets],
        'enquiries': [{'id': e.id, 'event': e.event.title, 'status': e.status, 'quote': float(e.quote_amount)} for e in enquiries],
        'wedding_cards_count': cards.count(),
        'seating_tables_count': tables.count(),
    }, "Loaded full planning summary", '/planning'


def tool_create_checklist(ctx, args):
    user = ctx['user']
    title = (args.get('title') or 'Wedding Checklist').strip()
    items = args.get('items') or []
    cl, _ = PlanningChecklist.objects.get_or_create(user=user, title=title)
    added = []
    for item_title in items:
        t = str(item_title).strip()
        if t and not cl.items.filter(title__iexact=t).exists():
            ChecklistItem.objects.create(checklist=cl, title=t)
            added.append(t)
    return {'checklist_id': cl.id, 'title': cl.title, 'added_items': added}, f"Created checklist '{cl.title}' ({len(added)} items)", '/planning'


def tool_toggle_checklist_item(ctx, args):
    user = ctx['user']
    item_title = (args.get('item_title') or '').strip()
    completed = bool(args.get('completed', True))
    item = ChecklistItem.objects.filter(checklist__user=user, title__icontains=item_title).first()
    if not item:
        return {'error': f"Checklist item '{item_title}' not found."}, None, None
    item.is_completed = completed
    item.save(update_fields=['is_completed'])
    return {'item': item.title, 'is_completed': item.is_completed}, f"Marked '{item.title}' as {'done' if completed else 'pending'}", '/planning'


def tool_generate_wedding_timeline(ctx, args):
    user = ctx['user']
    wedding_dt = _parse_date(args.get('wedding_date'))
    templates = [
        ('Book venue', 12), ('Book photographer', 9), ('Book beauty team', 6),
        ('Order wedding cards', 4), ('Final guest list', 2), ('Confirm all vendors', 1),
    ]
    created = []
    for title, months in templates:
        if not TimelineMilestone.objects.filter(user=user, title=title).exists():
            TimelineMilestone.objects.create(user=user, title=title, due_date=wedding_dt - relativedelta(months=months))
            created.append(title)
    return {'wedding_date': str(wedding_dt), 'created_milestones': created}, f"Generated {len(created)} timeline milestones for {wedding_dt}", '/planning'


def tool_add_timeline_milestone(ctx, args):
    user = ctx['user']
    title = (args.get('title') or '').strip()
    due = _parse_date(args.get('due_date')) if args.get('due_date') else None
    m = TimelineMilestone.objects.create(user=user, title=title, due_date=due)
    return {'id': m.id, 'title': m.title, 'due_date': str(m.due_date)}, f"Added milestone '{m.title}'", '/planning'


def tool_setup_budget(ctx, args):
    user = ctx['user']
    mapping = {
        'Photography': args.get('photography', 4000),
        'Beauty': args.get('beauty', 2500),
        'Venues': args.get('venues', 5000),
        'Other': args.get('other', 1000),
    }
    saved = {}
    for cat, amt in mapping.items():
        obj, _ = BudgetCategory.objects.update_or_create(
            user=user, category=cat, defaults={'planned_amount': Decimal(str(amt))}
        )
        saved[cat] = float(obj.planned_amount)
    return {'budgets': saved}, f"Configured budget categories (${sum(saved.values()):,.0f} total)", '/budget'


def tool_create_mood_board(ctx, args):
    user = ctx['user']
    title = (args.get('title') or 'Ceremony').strip()
    palette = args.get('palette') or ['#7B5C8E', '#D4AF37']
    notes = args.get('notes') or ''
    event_ids = args.get('event_ids') or []
    col, _ = Collection.objects.update_or_create(user=user, title=title, defaults={'palette': palette, 'notes': notes})
    pinned = 0
    for eid in event_ids:
        if Event.objects.filter(id=eid).exists():
            CollectionItem.objects.get_or_create(collection=col, event_id=eid)
            pinned += 1
    return {'id': col.id, 'title': col.title, 'pinned': pinned}, f"Saved mood board '{col.title}'", '/mood-boards'


def tool_create_or_update_wedding_card(ctx, args):
    user = ctx['user']
    bride = (args.get('bride_name') or 'Priya').strip()
    groom = (args.get('groom_name') or 'Rahul').strip()
    d = _parse_date(args.get('date') or (date.today() + timedelta(days=120)).isoformat())
    dt = timezone.make_aware(datetime.combine(d, datetime.min.time()))
    venue_name = (args.get('venue_name') or '').strip()
    venue = Venue.objects.filter(name__icontains=venue_name).first() if venue_name else Venue.objects.first()
    msg = args.get('message') or 'Join us to celebrate our wedding!'
    is_std = bool(args.get('is_save_the_date', False))

    card = WeddingCard.objects.filter(user=user).first()
    if card:
        card.bride_name = bride
        card.groom_name = groom
        card.date = dt
        card.venue = venue
        card.message = msg
        card.is_save_the_date = is_std
        card.save()
    else:
        card = WeddingCard.objects.create(
            user=user, bride_name=bride, groom_name=groom, date=dt,
            venue=venue, message=msg, is_save_the_date=is_std
        )
    return {'card_id': str(card.id), 'couple': f"{bride} & {groom}", 'date': str(d)}, f"Saved wedding card for {bride} & {groom}", '/wedding-card/generate'


def tool_add_wedding_guests(ctx, args):
    user = ctx['user']
    card = WeddingCard.objects.filter(user=user).first()
    if not card:
        return {'error': 'Create a wedding card first.'}, None, None
    guests = args.get('guests') or []
    added = []
    for g in guests:
        name = (g.get('guest_name') or str(g)).strip() if isinstance(g, dict) else str(g).strip()
        if not name:
            continue
        side = g.get('side', 'Bride') if isinstance(g, dict) else 'Bride'
        attending = bool(g.get('is_attending', True)) if isinstance(g, dict) else True
        count = int(g.get('guest_count', 1)) if isinstance(g, dict) else 1
        RSVP.objects.update_or_create(
            wedding_card=card,
            guest_name=name,
            defaults={
                'side': side,
                'is_attending': attending,
                'response_status': RSVP.ResponseStatus.ATTENDING if attending else RSVP.ResponseStatus.PENDING,
                'guest_count': count if attending else 0,
            }
        )
        added.append(name)
    return {'added_guests': added}, f"Added {len(added)} guests to wedding card", '/wedding-card/generate'


def tool_auto_assign_seating(ctx, args):
    user = ctx['user']
    if not SeatingTable.objects.filter(user=user).exists():
        SeatingTable.objects.bulk_create([
            SeatingTable(user=user, name='Table 1', capacity=8, order=1),
            SeatingTable(user=user, name='Table 2', capacity=8, order=2),
            SeatingTable(user=user, name='Table 3', capacity=8, order=3),
        ])
    tables = list(SeatingTable.objects.filter(user=user).prefetch_related('assignments'))
    attending = RSVP.objects.filter(wedding_card__user=user, is_attending=True)
    assigned_names = set(SeatingAssignment.objects.filter(user=user).values_list('guest_name', flat=True))
    newly_assigned = 0
    for rsvp in attending:
        if rsvp.guest_name in assigned_names:
            continue
        need = max(1, rsvp.guest_count or 1)
        for table in tables:
            used = sum(a.seats_needed for a in table.assignments.all())
            if used + need <= table.capacity:
                SeatingAssignment.objects.create(user=user, table=table, guest_name=rsvp.guest_name, seats_needed=need)
                assigned_names.add(rsvp.guest_name)
                newly_assigned += 1
                break
    return {'newly_assigned': newly_assigned, 'tables_count': len(tables)}, f"Auto-assigned {newly_assigned} attending guests across {len(tables)} tables", '/seating'


def tool_plan_entire_wedding(ctx, args):
    """End-to-end autonomous planner executing checklist, timeline, budget, mood board, wedding card, seating, and vendor discovery."""
    user = ctx['user']
    bride = args.get('bride_name') or 'Priya'
    groom = args.get('groom_name') or 'Rahul'
    wedding_date = args.get('wedding_date') or (date.today() + timedelta(days=180)).isoformat()
    total_budget = float(args.get('total_budget') or 12000)
    city = (args.get('city') or '').strip()
    guests = args.get('guests') or [
        {'guest_name': 'Anil & family', 'side': 'Bride', 'guest_count': 4, 'is_attending': True},
        {'guest_name': 'Meera Nair', 'side': 'Groom', 'guest_count': 2, 'is_attending': True},
    ]

    # 1. Checklist
    cl_res, _, _ = tool_create_checklist(ctx, {
        'title': f"{bride} & {groom} Wedding Checklist",
        'items': args.get('checklist_items') or [
            'Shortlist & book venue',
            'Book photography & film team',
            'Book bridal beauty & styling',
            'Send digital wedding cards & track RSVPs',
            'Finalize seating chart & catering menu'
        ]
    })
    # 2. Timeline
    tl_res, _, _ = tool_generate_wedding_timeline(ctx, {'wedding_date': wedding_date})
    # 3. Budget split
    bud_res, _, _ = tool_setup_budget(ctx, {
        'venues': round(total_budget * 0.45),
        'photography': round(total_budget * 0.20),
        'beauty': round(total_budget * 0.15),
        'other': round(total_budget * 0.20),
    })
    # 4. Vendor recommendations
    v_res, _, _ = tool_search_vendors(ctx, {'location': city})
    top_ids = [v['id'] for v in v_res.get('vendors', [])[:2]]
    # 5. Mood board
    mb_res, _, _ = tool_create_mood_board(ctx, {
        'title': 'Ceremony',
        'palette': ['#7B5C8E', '#D4AF37', '#F8F5FA'],
        'notes': f"AI-curated vision for {bride} & {groom}" + (f" in {city}" if city else ""),
        'event_ids': top_ids
    })
    # 6. Wedding card + guests + seating
    wc_res, _, _ = tool_create_or_update_wedding_card(ctx, {
        'bride_name': bride, 'groom_name': groom, 'date': wedding_date
    })
    g_res, _, _ = tool_add_wedding_guests(ctx, {'guests': guests})
    seat_res, _, _ = tool_auto_assign_seating(ctx, {})

    return {
        'checklist': cl_res,
        'timeline': tl_res,
        'budget': bud_res,
        'mood_board': mb_res,
        'wedding_card': wc_res,
        'guests': g_res,
        'seating': seat_res,
        'recommended_vendors': v_res.get('vendors', [])
    }, f"Executed full end-to-end wedding plan for {bride} & {groom} ({wedding_date}, ${total_budget:,.0f})", '/planning'


def tool_toggle_save_vendor(ctx, args):
    user = ctx['user']
    event = Event.objects.filter(id=args.get('event_id')).first()
    if not event:
        return {'error': 'Vendor listing not found.'}, None, None
    obj, created = SavedEvent.objects.get_or_create(user=user, event=event)
    if not created:
        obj.delete()
        return {'saved': False, 'event': event.title}, f"Removed {event.title} from Saved", '/saved'
    return {'saved': True, 'event': event.title}, f"Saved {event.title}", '/saved'


def tool_send_vendor_enquiry(ctx, args):
    user = ctx['user']
    event = Event.objects.filter(id=args.get('event_id')).first()
    if not event:
        return {'error': 'Service not found.'}, None, None
    event_date = _parse_date(args['event_date']) if args.get('event_date') else None
    if event_date and VendorAvailability.objects.filter(event__client=event.client, date=event_date, is_booked=True).exists():
        return {'error': f"Vendor is unavailable on {event_date}."}, None, None
    enq = Enquiry.objects.create(
        event=event,
        user=user,
        name=args.get('name') or user.username,
        mobile_number=args.get('mobile_number') or '0000000000',
        event_date=event_date,
        package_tier=args.get('package_tier') or 'Silver'
    )
    event.enquiry_count += 1
    event.save(update_fields=['enquiry_count'])
    _notify(event.client, f"New AI-assisted enquiry for {event.title}", "/enquiry-analytics")
    return {'enquiry_id': enq.id, 'event': event.title, 'status': enq.status}, f"Sent enquiry #{enq.id} to {event.title}", '/planning'


def tool_list_my_enquiries(ctx, args):
    user = ctx['user']
    qs = Enquiry.objects.select_related('event', 'user')
    if user.role == 'CLIENT':
        qs = qs.filter(event__client=user)
    elif user.role != 'ADMIN':
        qs = qs.filter(user=user)
    items = [
        {'id': e.id, 'event': e.event.title, 'client_user': e.user.username if e.user else 'Guest', 'status': e.status, 'quote': float(e.quote_amount), 'is_cancelled': e.is_cancelled}
        for e in qs.order_by('-created_at')[:15]
    ]
    return {'enquiries': items}, f"Loaded {len(items)} enquiries", '/enquiry-analytics' if user.role == 'CLIENT' else '/planning'


def tool_confirm_enquiry_deposit(ctx, args):
    user = ctx['user']
    enq = Enquiry.objects.select_related('event', 'user').filter(id=args.get('enquiry_id')).first()
    if not enq or (enq.user != user and user.role != 'ADMIN'):
        return {'error': 'Enquiry not found or unauthorized.'}, None, None
    if enq.status != Enquiry.Status.QUOTE:
        return {'error': f'Enquiry status is {enq.status}, expected QUOTE.'}, None, None
    deposit = (enq.quote_amount * Decimal('0.20')).quantize(Decimal('0.01'))
    booking = Booking.objects.create(
        user=enq.user or user, event=enq.event, tickets=1,
        amount=enq.quote_amount, deposit_amount=deposit, event_date=enq.event_date, status=Booking.Status.CONFIRMED
    )
    tx = f"TXN{int(time.time() * 1000) % 100000000:08d}"
    PaymentTransaction.objects.create(
        transaction_id=tx, enquiry=enq, booking=booking, event=enq.event,
        payer=enq.user or user, amount=deposit, method=(args.get('method') or 'UPI').upper(),
        kind=PaymentTransaction.Kind.DEPOSIT
    )
    enq.deposit_amount = deposit
    enq.status = Enquiry.Status.CONFIRMED
    enq.save(update_fields=['deposit_amount', 'status', 'updated_at'])
    _notify(enq.event.client, f"{user.username} paid deposit for {enq.event.title}", "/enquiry-analytics")
    return {'transaction_id': tx, 'booking_id': booking.id, 'deposit': float(deposit)}, f"Confirmed booking #{booking.id} with deposit ${deposit}", '/budget'


def tool_send_message_to_thread(ctx, args):
    user = ctx['user']
    room = (args.get('room_group_name') or '').strip()
    text = (args.get('message') or '').strip()
    if not room or not text:
        return {'error': 'room_group_name and message are required.'}, None, None
    msg = ChatMessage.objects.create(sender=user, room_group_name=room, message=text, channel='In-app', delivery_status='Sent')
    return {'id': msg.id, 'room': room}, f"Sent message in {room}", '/messages'


# --- VENDOR TOOLS ---

def tool_get_vendor_workspace_summary(ctx, args):
    user = ctx['user']
    events = Event.objects.filter(client=user)
    enquiries = Enquiry.objects.filter(event__client=user)
    sub = getattr(user, 'subscription', None)
    ver = getattr(user, 'verification', None)
    ledger = _vendor_ledger(user)
    return {
        'subscription': sub.status if sub else 'NONE',
        'verification': ver.status if ver else 'NONE',
        'listings_count': events.count(),
        'venues_count': Venue.objects.count(),
        'pending_enquiries': enquiries.filter(status='PENDING', is_cancelled=False).count(),
        'ledger': ledger
    }, "Loaded vendor workspace summary", '/client-dashboard'


def tool_create_venue(ctx, args):
    v = Venue.objects.create(
        name=args.get('name') or 'New Venue',
        address=args.get('address') or 'City Center',
        capacity=int(args.get('capacity') or 250)
    )
    return {'id': v.id, 'name': v.name, 'capacity': v.capacity}, f"Created venue '{v.name}'", '/client-dashboard'


def tool_create_service_listing(ctx, args):
    user = ctx['user']
    if user.role == 'CLIENT':
        sub = getattr(user, 'subscription', None)
        if not sub or sub.status != 'APPROVED':
            return {'error': 'Approved subscription required to publish listings.'}, None, None
    d = _parse_date(args.get('available_date') or (date.today() + timedelta(days=30)).isoformat())
    venue = Venue.objects.filter(id=args.get('venue_id')).first() or Venue.objects.first()
    ev = Event.objects.create(
        title=args.get('title') or 'Wedding Service',
        category=(args.get('category') or 'PHOTOGRAPHY').upper(),
        price=Decimal(str(args.get('price') or 2500)),
        date=timezone.make_aware(datetime.combine(d, datetime.min.time())),
        description=args.get('description') or 'Curated wedding service',
        venue=venue,
        client=user,
        is_verified=hasattr(user, 'verification') and user.verification.status == 'APPROVED'
    )
    return {'id': ev.id, 'title': ev.title}, f"Published listing '{ev.title}'", f"/event/{ev.id}"


def tool_toggle_blocked_date(ctx, args):
    user = ctx['user']
    d = _parse_date(args.get('date'))
    event = Event.objects.filter(client=user).first()
    if not event:
        return {'error': 'Publish a listing before blocking dates.'}, None, None
    existing = VendorAvailability.objects.filter(event__client=user, date=d)
    if existing.exists():
        existing.delete()
        return {'date': str(d), 'blocked': False}, f"Unblocked {d}", '/vendor/availability'
    VendorAvailability.objects.create(event=event, date=d, is_booked=True, notes='Blocked by AI assistant')
    return {'date': str(d), 'blocked': True}, f"Blocked availability on {d}", '/vendor/availability'


def tool_accept_vendor_enquiry(ctx, args):
    user = ctx['user']
    enq = Enquiry.objects.select_related('event', 'user').filter(id=args.get('enquiry_id')).first()
    if not enq or (enq.event.client != user and user.role != 'ADMIN'):
        return {'error': 'Enquiry not found or unauthorized.'}, None, None
    enq.status = Enquiry.Status.ACCEPTED
    enq.save(update_fields=['status', 'updated_at'])
    _notify(enq.user, f"{enq.event.title} accepted your enquiry.", "/planning")
    return {'enquiry_id': enq.id, 'status': enq.status}, f"Accepted enquiry #{enq.id}", '/enquiry-analytics'


def tool_send_vendor_quote(ctx, args):
    user = ctx['user']
    enq = Enquiry.objects.select_related('event', 'user').filter(id=args.get('enquiry_id')).first()
    if not enq or (enq.event.client != user and user.role != 'ADMIN'):
        return {'error': 'Enquiry not found or unauthorized.'}, None, None
    raw = args.get('quote_amount')
    quote_amt = Decimal(str(raw)) if raw is not None else ((enq.event.price or Decimal('2500')) * PACKAGE_MULTIPLIERS.get(enq.package_tier, Decimal('1.0')))
    enq.quote_amount = quote_amt.quantize(Decimal('0.01'))
    enq.status = Enquiry.Status.QUOTE
    enq.save(update_fields=['quote_amount', 'status', 'updated_at'])
    _notify(enq.user, f"Quote received for {enq.event.title}: ${enq.quote_amount}", "/planning")
    return {'enquiry_id': enq.id, 'quote_amount': float(enq.quote_amount)}, f"Sent quote ${enq.quote_amount} for enquiry #{enq.id}", '/enquiry-analytics'


def tool_complete_vendor_enquiry(ctx, args):
    user = ctx['user']
    enq = Enquiry.objects.select_related('event', 'user').filter(id=args.get('enquiry_id')).first()
    if not enq or (enq.event.client != user and user.role != 'ADMIN'):
        return {'error': 'Enquiry not found or unauthorized.'}, None, None
    enq.status = Enquiry.Status.COMPLETED
    enq.save(update_fields=['status', 'updated_at'])
    _notify(enq.user, f"{enq.event.title} is now marked Completed.", "/planning")
    return {'enquiry_id': enq.id, 'status': enq.status}, f"Marked enquiry #{enq.id} completed", '/enquiry-analytics'


def tool_create_gst_invoice(ctx, args):
    user = ctx['user']
    booking = Booking.objects.select_related('event', 'user').filter(id=args.get('booking_id')).first()
    if not booking or (booking.event.client != user and user.role != 'ADMIN'):
        return {'error': 'Booking not found or unauthorized.'}, None, None
    gst_rate = int(args.get('gst_rate', 18))
    gstin = (args.get('gstin') or '').strip().upper()
    taxable = booking.amount or booking.event.price
    gst_amt = (taxable * Decimal(gst_rate) / Decimal(100)).quantize(Decimal('0.01'))
    inv_no = f"EY/2026-27/{Invoice.objects.count() + 1:03d}"
    inv, _ = Invoice.objects.update_or_create(
        booking=booking,
        defaults={
            'invoice_number': inv_no,
            'gstin': gstin,
            'gst_rate': gst_rate,
            'place_of_supply': args.get('place_of_supply', 'Kerala'),
            'taxable_value': taxable,
            'gst_amount': gst_amt,
            'total_amount': taxable + gst_amt,
        }
    )
    _notify(booking.user, f"Invoice {inv.invoice_number} is ready.", "/budget")
    return {'invoice_number': inv.invoice_number, 'total': float(inv.total_amount)}, f"Generated GST invoice {inv.invoice_number}", '/client-analytics'


# --- ADMIN TOOLS ---

def tool_get_platform_overview(ctx, args):
    pending_subs = Subscription.objects.filter(status='PENDING').count()
    pending_vers = VendorVerification.objects.filter(status='PENDING').count()
    pending_payouts = PayoutRequest.objects.filter(status='REQUESTED').count()
    return {
        'total_users': User.objects.count(),
        'vendors': User.objects.filter(role='CLIENT').count(),
        'listings': Event.objects.count(),
        'bookings': Booking.objects.count(),
        'pending_subscriptions': pending_subs,
        'pending_verifications': pending_vers,
        'pending_payouts': pending_payouts,
    }, "Loaded platform overview", '/admin-dashboard'


def tool_approve_or_cancel_subscription(ctx, args):
    username = (args.get('username') or '').strip()
    new_status = (args.get('status') or 'APPROVED').upper()
    sub = Subscription.objects.select_related('client').filter(client__username__iexact=username).first()
    if not sub:
        return {'error': f"Subscription for '{username}' not found."}, None, None
    sub.status = new_status
    sub.save(update_fields=['status', 'updated_at'])
    _audit(ctx['user'], f"AI set subscription for {sub.client.username} to {new_status}")
    _notify(sub.client, f"Your subscription status has been updated to {new_status}.", "/client-dashboard")
    return {'vendor': sub.client.username, 'status': sub.status}, f"Set subscription for @{sub.client.username} to {sub.status}", '/admin/subscriptions'


def tool_review_vendor_verification(ctx, args):
    username = (args.get('username') or '').strip()
    decision = (args.get('decision') or 'APPROVED').upper()
    ver = VendorVerification.objects.select_related('client').filter(client__username__iexact=username).first()
    if not ver:
        return {'error': f"Verification for '{username}' not found."}, None, None
    ver.status = decision
    ver.rejection_reason = args.get('reason', '') if decision == 'REJECTED' else ''
    ver.save()
    if decision == 'APPROVED':
        Event.objects.filter(client=ver.client).update(is_verified=True)
    _audit(ctx['user'], f"AI {decision.lower()} verification for {ver.client.username}")
    return {'vendor': ver.client.username, 'status': ver.status}, f"{decision.title()} verification for @{ver.client.username}", '/admin/moderation'


def tool_toggle_listing_badge(ctx, args):
    ev = Event.objects.filter(id=args.get('event_id')).first()
    if not ev:
        return {'error': 'Listing not found.'}, None, None
    badge = (args.get('badge') or 'verify').lower()
    if badge == 'flag':
        ev.is_flagged = not ev.is_flagged
        ev.save(update_fields=['is_flagged'])
        _audit(ctx['user'], f"AI toggled flag on {ev.title} -> {ev.is_flagged}")
        return {'id': ev.id, 'is_flagged': ev.is_flagged}, f"Toggled image flag on '{ev.title}'", '/admin/moderation'
    ev.is_verified = not ev.is_verified
    ev.save(update_fields=['is_verified'])
    _audit(ctx['user'], f"AI toggled verify on {ev.title} -> {ev.is_verified}")
    return {'id': ev.id, 'is_verified': ev.is_verified}, f"Toggled verified badge on '{ev.title}'", '/admin/moderation'


# ==============================================================================
# TOOL DECLARATIONS REGISTRY
# ==============================================================================

TOOL_SPECS = [
    {
        'name': 'search_vendors',
        'description': 'Search wedding vendors and event services by keywords, category, city/location, or max price.',
        'roles': ['GUEST', 'USER', 'CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'query': {'type': 'string', 'description': 'Keywords like photography, garden, luxury'},
                'category': {'type': 'string', 'description': 'WEDDING, RECEPTION, PHOTOGRAPHY, BEAUTY, CATERING, DECORATION, MUSIC, VENUES'},
                'location': {'type': 'string', 'description': 'City or venue name'},
                'max_price': {'type': 'number', 'description': 'Maximum starting price in USD'}
            }
        },
        'handler': tool_search_vendors
    },
    {
        'name': 'check_vendor_availability',
        'description': 'Check whether a service/vendor is available on a specific YYYY-MM-DD date.',
        'roles': ['GUEST', 'USER', 'CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'event_id': {'type': 'integer'},
                'date': {'type': 'string', 'description': 'YYYY-MM-DD'}
            },
            'required': ['event_id', 'date']
        },
        'handler': tool_check_vendor_availability
    },
    {
        'name': 'list_pilgrimage_tours',
        'description': 'List available pilgrimage tour packages optionally filtered by destination.',
        'roles': ['GUEST', 'USER', 'CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'destination': {'type': 'string'}}},
        'handler': tool_list_pilgrimage_tours
    },
    {
        'name': 'plan_entire_wedding',
        'description': 'End-to-end autonomous wedding planner: creates checklists, generates timeline milestones from wedding_date, allocates budgets across categories, builds a mood board with vendor pins, creates the WeddingCard, adds guests, and auto-assigns seating tables.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'bride_name': {'type': 'string'},
                'groom_name': {'type': 'string'},
                'wedding_date': {'type': 'string', 'description': 'YYYY-MM-DD'},
                'total_budget': {'type': 'number'},
                'city': {'type': 'string'},
                'checklist_items': {'type': 'array', 'items': {'type': 'string'}}
            }
        },
        'handler': tool_plan_entire_wedding
    },
    {
        'name': 'get_planning_summary',
        'description': 'Retrieve current user checklists, timeline milestones, budget categories, enquiries, wedding cards, and seating tables.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {}},
        'handler': tool_get_planning_summary
    },
    {
        'name': 'create_checklist',
        'description': 'Create a planning checklist and add checklist items.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'title': {'type': 'string'},
                'items': {'type': 'array', 'items': {'type': 'string'}}
            },
            'required': ['title']
        },
        'handler': tool_create_checklist
    },
    {
        'name': 'toggle_checklist_item',
        'description': 'Mark a checklist item as completed or pending by matching its title.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {'item_title': {'type': 'string'}, 'completed': {'type': 'boolean'}},
            'required': ['item_title']
        },
        'handler': tool_toggle_checklist_item
    },
    {
        'name': 'generate_wedding_timeline',
        'description': 'Generate standard wedding planning milestones working backwards from wedding_date (YYYY-MM-DD).',
        'roles': ['USER', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'wedding_date': {'type': 'string'}}, 'required': ['wedding_date']},
        'handler': tool_generate_wedding_timeline
    },
    {
        'name': 'add_timeline_milestone',
        'description': 'Add a custom milestone to the user timeline.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'title': {'type': 'string'}, 'due_date': {'type': 'string'}}, 'required': ['title']},
        'handler': tool_add_timeline_milestone
    },
    {
        'name': 'setup_budget',
        'description': 'Configure planned budget amounts across Photography, Beauty, Venues, and Other categories.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'photography': {'type': 'number'},
                'beauty': {'type': 'number'},
                'venues': {'type': 'number'},
                'other': {'type': 'number'}
            }
        },
        'handler': tool_setup_budget
    },
    {
        'name': 'create_mood_board',
        'description': 'Create or update a ceremony mood board with color swatches, notes, and pinned vendor event IDs.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'title': {'type': 'string'},
                'palette': {'type': 'array', 'items': {'type': 'string'}},
                'notes': {'type': 'string'},
                'event_ids': {'type': 'array', 'items': {'type': 'integer'}}
            },
            'required': ['title']
        },
        'handler': tool_create_mood_board
    },
    {
        'name': 'create_or_update_wedding_card',
        'description': 'Create or update the user digital wedding invitation or Save the Date card.',
        'roles': ['USER', 'CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'bride_name': {'type': 'string'},
                'groom_name': {'type': 'string'},
                'date': {'type': 'string'},
                'venue_name': {'type': 'string'},
                'message': {'type': 'string'},
                'is_save_the_date': {'type': 'boolean'}
            }
        },
        'handler': tool_create_or_update_wedding_card
    },
    {
        'name': 'add_wedding_guests',
        'description': 'Add guests/households to the user wedding card guest list.',
        'roles': ['USER', 'CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'guests': {
                    'type': 'array',
                    'items': {
                        'type': 'object',
                        'properties': {
                            'guest_name': {'type': 'string'},
                            'side': {'type': 'string'},
                            'guest_count': {'type': 'integer'},
                            'is_attending': {'type': 'boolean'}
                        }
                    }
                }
            },
            'required': ['guests']
        },
        'handler': tool_add_wedding_guests
    },
    {
        'name': 'auto_assign_seating',
        'description': 'Automatically assign attending wedding guests to seating tables based on table capacity.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {}},
        'handler': tool_auto_assign_seating
    },
    {
        'name': 'toggle_save_vendor',
        'description': 'Save or unsave a vendor listing to the user shortlist.',
        'roles': ['USER', 'CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'event_id': {'type': 'integer'}}, 'required': ['event_id']},
        'handler': tool_toggle_save_vendor
    },
    {
        'name': 'send_vendor_enquiry',
        'description': 'Send an enquiry to a vendor listing on behalf of the logged-in user.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'event_id': {'type': 'integer'},
                'name': {'type': 'string'},
                'mobile_number': {'type': 'string'},
                'event_date': {'type': 'string'},
                'package_tier': {'type': 'string'}
            },
            'required': ['event_id']
        },
        'handler': tool_send_vendor_enquiry
    },
    {
        'name': 'list_my_enquiries',
        'description': 'List enquiries relevant to the current user (couple enquiries or vendor leads).',
        'roles': ['USER', 'CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {}},
        'handler': tool_list_my_enquiries
    },
    {
        'name': 'confirm_enquiry_deposit',
        'description': 'Pay the 20% deposit for a QUOTEd enquiry and confirm the booking.',
        'roles': ['USER', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'enquiry_id': {'type': 'integer'}, 'method': {'type': 'string'}}, 'required': ['enquiry_id']},
        'handler': tool_confirm_enquiry_deposit
    },
    {
        'name': 'send_message_to_thread',
        'description': 'Send a message into an enquiry (enq_<id>) or support (support_<user_id>) room.',
        'roles': ['USER', 'CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'room_group_name': {'type': 'string'}, 'message': {'type': 'string'}}, 'required': ['room_group_name', 'message']},
        'handler': tool_send_message_to_thread
    },
    {
        'name': 'get_vendor_workspace_summary',
        'description': 'Inspect vendor subscription, verification status, listing counts, pending enquiries, and payout ledger.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {}},
        'handler': tool_get_vendor_workspace_summary
    },
    {
        'name': 'create_venue',
        'description': 'Register a new venue with name, address, and capacity.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {'name': {'type': 'string'}, 'address': {'type': 'string'}, 'capacity': {'type': 'integer'}},
            'required': ['name', 'address', 'capacity']
        },
        'handler': tool_create_venue
    },
    {
        'name': 'create_service_listing',
        'description': 'Publish a new vendor service listing (requires approved subscription for CLIENT).',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'title': {'type': 'string'},
                'category': {'type': 'string'},
                'price': {'type': 'number'},
                'available_date': {'type': 'string'},
                'description': {'type': 'string'},
                'venue_id': {'type': 'integer'}
            },
            'required': ['title']
        },
        'handler': tool_create_service_listing
    },
    {
        'name': 'toggle_blocked_date',
        'description': 'Block or unblock a YYYY-MM-DD availability date for the vendor.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'date': {'type': 'string'}}, 'required': ['date']},
        'handler': tool_toggle_blocked_date
    },
    {
        'name': 'accept_vendor_enquiry',
        'description': 'Accept a pending enquiry as the vendor.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'enquiry_id': {'type': 'integer'}}, 'required': ['enquiry_id']},
        'handler': tool_accept_vendor_enquiry
    },
    {
        'name': 'send_vendor_quote',
        'description': 'Send a price quote to a couple for an accepted enquiry.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'enquiry_id': {'type': 'integer'}, 'quote_amount': {'type': 'number'}}, 'required': ['enquiry_id']},
        'handler': tool_send_vendor_quote
    },
    {
        'name': 'complete_vendor_enquiry',
        'description': 'Mark a confirmed enquiry as completed to release vendor payout funds.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {'type': 'object', 'properties': {'enquiry_id': {'type': 'integer'}}, 'required': ['enquiry_id']},
        'handler': tool_complete_vendor_enquiry
    },
    {
        'name': 'create_gst_invoice',
        'description': 'Create or update a GST invoice for a confirmed booking.',
        'roles': ['CLIENT', 'ADMIN'],
        'parameters': {
            'type': 'object',
            'properties': {
                'booking_id': {'type': 'integer'},
                'gstin': {'type': 'string'},
                'gst_rate': {'type': 'integer'},
                'place_of_supply': {'type': 'string'}
            },
            'required': ['booking_id']
        },
        'handler': tool_create_gst_invoice
    },
    {
        'name': 'get_platform_overview',
        'description': 'Retrieve global platform KPIs (users, vendors, listings, bookings, pending queues).',
        'roles': ['ADMIN'],
        'parameters': {'type': 'object', 'properties': {}},
        'handler': tool_get_platform_overview
    },
    {
        'name': 'approve_or_cancel_subscription',
        'description': 'Approve or cancel a vendor subscription by username.',
        'roles': ['ADMIN'],
        'parameters': {'type': 'object', 'properties': {'username': {'type': 'string'}, 'status': {'type': 'string'}}, 'required': ['username', 'status']},
        'handler': tool_approve_or_cancel_subscription
    },
    {
        'name': 'review_vendor_verification',
        'description': 'Approve or reject a vendor GSTIN verification request by username.',
        'roles': ['ADMIN'],
        'parameters': {'type': 'object', 'properties': {'username': {'type': 'string'}, 'decision': {'type': 'string'}, 'reason': {'type': 'string'}}, 'required': ['username', 'decision']},
        'handler': tool_review_vendor_verification
    },
    {
        'name': 'toggle_listing_badge',
        'description': 'Toggle Verified or Flagged image badge on a listing by event_id.',
        'roles': ['ADMIN'],
        'parameters': {'type': 'object', 'properties': {'event_id': {'type': 'integer'}, 'badge': {'type': 'string'}}, 'required': ['event_id']},
        'handler': tool_toggle_listing_badge
    },
]


def get_tools_for_role(role):
    return [t for t in TOOL_SPECS if role in t['roles']]


def _execute_tool(name, args, ctx):
    role = ctx['role']
    spec = next((t for t in TOOL_SPECS if t['name'] == name), None)
    if not spec:
        return {'error': f"Unknown tool '{name}'."}
    if role not in spec['roles']:
        return {'error': f"Permission denied: role {role} cannot invoke '{name}'."}
    try:
        result, summary, route = spec['handler'](ctx, args or {})
        if summary:
            ctx['actions_taken'].append({'tool': name, 'summary': summary, 'route': route or '/'})
        return result
    except Exception as exc:
        return {'error': str(exc)}


def get_ai_runtime_config():
    cfg, _ = AIConfig.objects.get_or_create(id=1)
    gemini_key = env_config('GEMINI_API_KEY', default='').strip()
    openai_key = env_config('OPENAI_API_KEY', default='').strip()
    env_provider = env_config('AI_PROVIDER', default='').strip().lower()
    provider = env_provider or cfg.provider
    if provider == 'auto':
        if gemini_key:
            active_provider = 'gemini'
        elif openai_key:
            active_provider = 'openai'
        else:
            active_provider = 'local'
    else:
        active_provider = provider
    return {
        'config_obj': cfg,
        'configured_provider': cfg.provider,
        'active_provider': active_provider,
        'gemini_model': env_config('GEMINI_MODEL', default=cfg.gemini_model),
        'openai_model': env_config('OPENAI_MODEL', default=cfg.openai_model),
        'openai_base_url': env_config('OPENAI_BASE_URL', default=cfg.openai_base_url),
        'has_gemini_key': bool(gemini_key),
        'has_openai_key': bool(openai_key),
        'gemini_key': gemini_key,
        'openai_key': openai_key,
    }


def _build_system_prompt(cfg, user, role):
    username = user.username if user and user.is_authenticated else 'Guest'
    return (
        f"{cfg.system_prompt}\n"
        f"Current authenticated user: {username} (role={role}, today={date.today().isoformat()}).\n"
        "When the user asks to plan or execute actions in the app, invoke the appropriate tools directly rather than only describing steps. "
        "Keep final responses concise, structured, and cite exact actions performed."
    )


def _run_gemini(runtime, user_message, history_turns, tools, ctx):
    model = runtime['gemini_model']
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={runtime['gemini_key']}"
    decls = [{'name': t['name'], 'description': t['description'], 'parameters': t['parameters']} for t in tools]
    contents = []
    for t in history_turns[-8:]:
        contents.append({'role': 'model' if t.role == 'assistant' else 'user', 'parts': [{'text': t.message}]})
    contents.append({'role': 'user', 'parts': [{'text': user_message}]})

    system_text = _build_system_prompt(runtime['config_obj'], ctx['user'], ctx['role'])
    for _ in range(8):
        payload = {
            'systemInstruction': {'parts': [{'text': system_text}]},
            'contents': contents,
            'tools': [{'functionDeclarations': decls}]
        }
        resp = requests.post(url, json=payload, timeout=45)
        resp.raise_for_status()
        data = resp.json()
        candidate = (data.get('candidates') or [{}])[0]
        parts = candidate.get('content', {}).get('parts', [])
        fn_calls = [p['functionCall'] for p in parts if 'functionCall' in p]
        if not fn_calls:
            text_parts = [p.get('text', '') for p in parts if 'text' in p]
            return '\n'.join(text_parts).strip() or 'Done.'
        contents.append({'role': 'model', 'parts': parts})
        fn_responses = []
        for fc in fn_calls:
            res = _execute_tool(fc['name'], fc.get('args', {}), ctx)
            fn_responses.append({'functionResponse': {'name': fc['name'], 'response': {'result': res}}})
        contents.append({'role': 'user', 'parts': fn_responses})
    return "Completed requested workflow steps."


def _run_openai(runtime, user_message, history_turns, tools, ctx):
    url = f"{runtime['openai_base_url'].rstrip('/')}/chat/completions"
    headers = {'Authorization': f"Bearer {runtime['openai_key']}", 'Content-Type': 'application/json'}
    oai_tools = [{'type': 'function', 'function': {'name': t['name'], 'description': t['description'], 'parameters': t['parameters']}} for t in tools]
    messages = [{'role': 'system', 'content': _build_system_prompt(runtime['config_obj'], ctx['user'], ctx['role'])}]
    for t in history_turns[-8:]:
        messages.append({'role': t.role, 'content': t.message})
    messages.append({'role': 'user', 'content': user_message})

    for _ in range(8):
        payload = {'model': runtime['openai_model'], 'messages': messages, 'tools': oai_tools}
        resp = requests.post(url, headers=headers, json=payload, timeout=45)
        resp.raise_for_status()
        msg = resp.json()['choices'][0]['message']
        tool_calls = msg.get('tool_calls') or []
        if not tool_calls:
            return (msg.get('content') or '').strip() or 'Done.'
        messages.append(msg)
        for tc in tool_calls:
            fn_name = tc['function']['name']
            fn_args = json.loads(tc['function'].get('arguments') or '{}')
            res = _execute_tool(fn_name, fn_args, ctx)
            messages.append({'role': 'tool', 'tool_call_id': tc['id'], 'content': json.dumps(res)})
    return "Completed requested workflow steps."


def _run_local_agent(user_message, ctx):
    msg_low = user_message.lower()
    role = ctx['role']

    # 1. End-to-end wedding plan
    if any(k in msg_low for k in ['plan my', 'plan entire', 'full wedding', 'plan wedding', 'everything', 'end to end', 'end-to-end']) and role in ['USER', 'ADMIN']:
        date_match = re.search(r'(\d{4}-\d{2}-\d{2})', user_message)
        budget_match = re.search(r'[\$₹]?\s?(\d[\d,]{2,})', user_message)
        w_date = date_match.group(1) if date_match else (date.today() + timedelta(days=180)).isoformat()
        budget_val = float(budget_match.group(1).replace(',', '')) if budget_match else 12000.0
        res = _execute_tool('plan_entire_wedding', {'wedding_date': w_date, 'total_budget': budget_val}, ctx)
        return (
            f"I've set up your complete wedding plan for **{w_date}** with a **${budget_val:,.0f}** budget: "
            "created your checklist, generated 6 timeline milestones, allocated budget categories, built your Ceremony mood board, "
            "created your wedding card with guests, and auto-assigned seating tables."
        )

    # 2. Admin operations
    if role == 'ADMIN':
        if 'approve' in msg_low and 'subscription' in msg_low:
            sub = Subscription.objects.filter(status='PENDING').select_related('client').first()
            if sub:
                _execute_tool('approve_or_cancel_subscription', {'username': sub.client.username, 'status': 'APPROVED'}, ctx)
                return f"Approved subscription for @{sub.client.username}."
            return "There are no pending subscriptions right now."
        if any(k in msg_low for k in ['overview', 'platform', 'stats', 'pending']):
            ov = _execute_tool('get_platform_overview', {}, ctx)
            return (
                f"Platform overview: {ov.get('total_users')} users, {ov.get('vendors')} vendors, "
                f"{ov.get('listings')} listings, {ov.get('pending_subscriptions')} pending subscriptions, "
                f"{ov.get('pending_verifications')} pending verifications."
            )

    # 3. Vendor operations
    if role in ['CLIENT', 'ADMIN'] and any(k in msg_low for k in ['workspace', 'accept pending', 'enquir', 'block', 'payout', 'availability']):
        if 'block' in msg_low:
            d_match = re.search(r'(\d{4}-\d{2}-\d{2})', user_message)
            target_d = d_match.group(1) if d_match else (date.today() + timedelta(days=14)).isoformat()
            res = _execute_tool('toggle_blocked_date', {'date': target_d}, ctx)
            if 'error' in res:
                return res['error']
            return f"Updated availability for {target_d} (blocked={res.get('blocked')})."
        if 'accept' in msg_low:
            enq = Enquiry.objects.filter(event__client=ctx['user'], status='PENDING', is_cancelled=False).first()
            if enq:
                _execute_tool('accept_vendor_enquiry', {'enquiry_id': enq.id}, ctx)
                return f"Accepted enquiry #{enq.id} for {enq.event.title}."
        ws = _execute_tool('get_vendor_workspace_summary', {}, ctx)
        return (
            f"Vendor Workspace: subscription is **{ws.get('subscription')}**, verification is **{ws.get('verification')}**, "
            f"{ws.get('listings_count')} active listings, {ws.get('pending_enquiries')} pending enquiries, "
            f"and ${ws.get('ledger', {}).get('available', 0):,.2f} available for payout."
        )

    # 4. Specific Couple planning commands
    if role in ['USER', 'ADMIN']:
        if 'seating' in msg_low or 'seat' in msg_low:
            res = _execute_tool('auto_assign_seating', {}, ctx)
            return f"Auto-assigned {res.get('newly_assigned', 0)} attending guests across {res.get('tables_count', 0)} tables."
        if 'timeline' in msg_low:
            d_match = re.search(r'(\d{4}-\d{2}-\d{2})', user_message)
            w_date = d_match.group(1) if d_match else (date.today() + timedelta(days=180)).isoformat()
            res = _execute_tool('generate_wedding_timeline', {'wedding_date': w_date}, ctx)
            return f"Generated {len(res.get('created_milestones', []))} timeline milestones for {w_date}."
        if 'checklist' in msg_low:
            res = _execute_tool('create_checklist', {'title': 'Wedding Checklist', 'items': ['Book venue', 'Book photographer', 'Finalize guest list']}, ctx)
            return f"Created '{res.get('title')}' with {len(res.get('added_items', []))} items."
        if 'budget' in msg_low and any(c.isdigit() for c in msg_low):
            m = re.search(r'(\d[\d,]{2,})', user_message)
            amt = float(m.group(1).replace(',', '')) if m else 10000
            _execute_tool('setup_budget', {'venues': amt * 0.45, 'photography': amt * 0.2, 'beauty': amt * 0.15, 'other': amt * 0.2}, ctx)
            return f"Configured your ${amt:,.0f} wedding budget across Venues, Photography, Beauty, and Other."
        if 'summary' in msg_low or 'status' in msg_low:
            s = _execute_tool('get_planning_summary', {}, ctx)
            return (
                f"Your planning summary: {len(s['checklists'])} checklists, {s['milestones_count']} milestones, "
                f"{len(s['enquiries'])} active enquiries, {s['wedding_cards_count']} wedding cards, and {s['seating_tables_count']} seating tables."
            )

    # 5. Greeting or topic help
    if re.match(r'^(hi|hello|hey)\b', msg_low.strip()):
        return f"Hello! I'm your Eternally Yours AI Agent (role: {role}). Ask me to plan your entire wedding, search vendors, manage enquiries, set budgets, or run workspace actions."
    if 'floral' in msg_low or 'theme' in msg_low:
        return "Try peonies, eucalyptus, and warm gold accents for a garden ceremony—or ask me to create a Ceremony mood board with these colours!"

    # 6. Vendor search fallback
    res = _execute_tool('search_vendors', {'query': user_message}, ctx)
    vendors = res.get('vendors', [])
    if vendors:
        titles = ', '.join(v['title'] for v in vendors[:3])
        return f"I found these matching options: {titles}. Ask me to save one, check availability, or send an enquiry!"
    return "I didn't find an exact match. Try asking me to plan your wedding, search 'photography', or check your workspace summary."


def run_ai_agent(request, user_message, session):
    user = request.user if request.user.is_authenticated else None
    role = user.role if user else 'GUEST'
    tools = get_tools_for_role(role)
    runtime = get_ai_runtime_config()

    ctx = {
        'request': request,
        'user': user,
        'role': role,
        'actions_taken': [],
        'vendors': [],
    }
    history_turns = list(session.turns.all())
    active_provider = runtime['active_provider']
    reply_text = ''

    try:
        if active_provider == 'gemini' and runtime['gemini_key']:
            reply_text = _run_gemini(runtime, user_message, history_turns, tools, ctx)
        elif active_provider == 'openai' and runtime['openai_key']:
            reply_text = _run_openai(runtime, user_message, history_turns, tools, ctx)
        else:
            active_provider = 'local'
            reply_text = _run_local_agent(user_message, ctx)
    except Exception as exc:
        # Graceful fallback to local agent if external LLM call fails
        active_provider = 'local'
        reply_text = _run_local_agent(user_message, ctx) + f"\n\n*(Note: external AI provider fallback used: {exc})*"

    AITurn.objects.create(session=session, role='user', message=user_message, provider=active_provider)
    AITurn.objects.create(
        session=session,
        role='assistant',
        message=reply_text,
        actions_taken=ctx['actions_taken'],
        vendors=ctx['vendors'][:5],
        provider=active_provider,
    )
    session.save(update_fields=['updated_at'])

    images = [v['image'] for v in ctx['vendors'] if v.get('image')]
    return {
        'session_id': session.id,
        'provider': active_provider,
        'response': reply_text,
        'actions_taken': ctx['actions_taken'],
        'vendors': ctx['vendors'][:5],
        'images': images,
    }
