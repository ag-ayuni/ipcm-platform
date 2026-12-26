"""Display currency. All amounts are stored in Saudi Riyal (SAR), as imported from P6.
When the display currency is USD they are converted with the configured rate (SAR per 1 USD; the riyal is pegged at 3.75)."""
from decimal import Decimal

CURRENCIES = {"SAR": "Saudi Riyal", "USD": "US Dollar"}


def setting():
    from .models import SystemSetting
    s = SystemSetting.get()
    return s.currency, (s.usd_rate or Decimal("3.75"))


def conv(v, cur=None):
    """SAR amount → amount in the display currency (float)."""
    code, rate = cur or setting()
    v = float(v or 0)
    return v / float(rate) if code == "USD" else v


def code():
    return setting()[0]


def scale():
    from .models import SystemSetting
    return SystemSetting.get().money_scale or "auto"


def money_text(v, cur=None, how=None):
    """Amount with its unit, following System settings → Amounts shown as:
    auto  '19.94 M SAR' · '850.50 K SAR' · '820 SAR'   K  '19,940.00 K SAR'   M  '0.85 M SAR'   full  '19,940,312 SAR'."""
    cur = cur or setting()
    how = how or scale()
    n = conv(v, cur)
    a = abs(n)
    if how == "full" or (how == "auto" and a < 1_000):
        return f"{n:,.0f} {cur[0]}"
    if how == "K" or (how == "auto" and a < 1_000_000):
        return f"{n / 1e3:,.2f} K {cur[0]}"
    return f"{n / 1e6:,.2f} M {cur[0]}"


def money_m(v, cur=None):
    """Amount text used in headlines, notifications and alerts (name kept for existing callers)."""
    return money_text(v, cur)
