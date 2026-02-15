"""Configuration for Rwanda Macroeconomics Dashboard."""

# Data source URLs
NISR_BASE_URL = "https://www.statistics.gov.rw"
NISR_GDP_URL = f"{NISR_BASE_URL}/statistical-publications/gross-domestic-product"
NISR_CPI_URL = f"{NISR_BASE_URL}/statistical-publications/subject/consumer-price-index-(cpi)/reports"
NISR_LFS_URL = f"{NISR_BASE_URL}/data-sources/surveys/Labour-Force-Survey/labour-force-survey-2025"

BNR_BASE_URL = "https://www.bnr.rw"
BNR_STATISTICS_URL = f"{BNR_BASE_URL}/browse-in/statistics/"
BNR_MONETARY_POLICY_URL = f"{BNR_BASE_URL}/monetary-policy/"

# Open data portals
OPEN_DATA_PORTAL = "https://rwanda.opendataforafrica.org"

# Scraper settings
REQUEST_TIMEOUT = 30  # seconds
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}
MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds

# Database
DATABASE_PATH = "dashboard/data/macroeconomics.db"

# Scheduler settings (in minutes)
SCRAPE_INTERVAL_MINUTES = 360  # Check for updates every 6 hours

# Dashboard theme colors
COLORS = {
    "primary": "#00A0DC",       # Rwanda blue
    "secondary": "#009739",     # Rwanda green
    "accent": "#FAD201",        # Rwanda yellow
    "danger": "#E63946",
    "success": "#2D6A4F",
    "background": "#0E1117",
    "card_bg": "#1E2530",
    "text": "#FAFAFA",
    "text_secondary": "#8B949E",
}

# KPI display
CURRENCY_SYMBOL = "FRW"
