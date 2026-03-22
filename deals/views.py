from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render

from .models import Deal
from .services import get_deal_for_user, list_deals_for_user

@login_required
def deal_list(request):
    deals = list_deals_for_user(user=request.user)
    return render(request, 'deals/deal_list.html', {'deals': deals})

@login_required
def deal_detail(request, deal_id):
    try:
        deal = get_deal_for_user(deal_id=deal_id, user=request.user)
    except PermissionDenied:
        raise
    except Deal.DoesNotExist as exc:
        raise Http404 from exc
    return render(request, 'deals/deal_detail.html', {'deal': deal})
