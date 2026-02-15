"""Display formatting utilities for the dashboard."""


def format_percentage(value, decimals=1):
    """Format a number as a percentage string."""
    if value is None:
        return "N/A"
    return f"{value:,.{decimals}f}%"


def format_number(value, decimals=1):
    """Format a number with thousands separators."""
    if value is None:
        return "N/A"
    return f"{value:,.{decimals}f}"


def format_currency(value, symbol="FRW", decimals=0):
    """Format a number as currency."""
    if value is None:
        return "N/A"
    return f"{symbol} {value:,.{decimals}f}"


def format_billions(value, symbol="FRW"):
    """Format a large number in billions."""
    if value is None:
        return "N/A"
    return f"{symbol} {value:,.0f}B"


def trend_indicator(current, previous):
    """Return a trend arrow and color based on direction of change."""
    if current is None or previous is None:
        return "", "gray"
    diff = current - previous
    if abs(diff) < 0.01:
        return "→", "gray"
    elif diff > 0:
        return "▲", "green"
    else:
        return "▼", "red"


def quarter_label(year, quarter):
    """Create a readable quarter label."""
    return f"{quarter} {year}"


def month_label(year, month):
    """Create a readable month label."""
    months = [
        "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ]
    if 1 <= month <= 12:
        return f"{months[month]} {year}"
    return f"{month}/{year}"
