from .razorpay_route import RazorpayRouteAdapter
from .cashfree_easy_split import CashfreeEasySplitAdapter


def get_provider_adapter(provider_code: str):
    if provider_code == 'CASHFREE_EASY_SPLIT':
        return CashfreeEasySplitAdapter()
    return RazorpayRouteAdapter()
