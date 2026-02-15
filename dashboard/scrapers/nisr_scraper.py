"""Scraper for National Institute of Statistics of Rwanda (NISR) data.

Fetches GDP, CPI/Inflation, and Employment statistics from NISR
published reports and web pages.
"""

import re
import logging
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from dashboard.config import (
    NISR_BASE_URL,
    NISR_GDP_URL,
    NISR_CPI_URL,
    NISR_LFS_URL,
    REQUEST_HEADERS,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
)

logger = logging.getLogger(__name__)

QUARTER_MAP = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}


class NISRScraper:
    """Scrapes GDP, CPI, and employment data from NISR."""

    def __init__(self, db_manager):
        self.db = db_manager
        self.session = requests.Session()
        self.session.headers.update(REQUEST_HEADERS)

    def _fetch_page(self, url):
        """Fetch a web page with retries."""
        import time

        for attempt in range(MAX_RETRIES):
            try:
                resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY * (attempt + 1))
        return None

    def _fetch_pdf(self, url):
        """Fetch and parse a PDF document."""
        try:
            import pdfplumber
            import io

            resp = self._fetch_page(url)
            if not resp:
                return None
            pdf = pdfplumber.open(io.BytesIO(resp.content))
            text = ""
            for page in pdf.pages:
                text += page.extract_text() or ""
            pdf.close()
            return text
        except Exception as e:
            logger.error(f"Error parsing PDF from {url}: {e}")
            return None

    # ── GDP ──────────────────────────────────────────────────────────────

    def scrape_gdp(self):
        """Scrape GDP data from NISR website and reports."""
        logger.info("Scraping NISR GDP data...")
        updated = False

        # Strategy 1: Scrape NISR GDP publications page
        try:
            updated = self._scrape_gdp_publications()
        except Exception as e:
            logger.warning(f"NISR GDP page scrape failed: {e}")

        # Strategy 2: Try specific quarterly report PDFs
        if not updated:
            try:
                updated = self._scrape_gdp_pdfs()
            except Exception as e:
                logger.warning(f"NISR GDP PDF scrape failed: {e}")

        # Strategy 3: Ensure baseline data exists
        if not updated:
            self._ensure_gdp_baseline()

        self.db.log_scrape(
            "NISR", "gdp",
            "success" if updated else "baseline",
            "Scraped live data" if updated else "Using baseline data",
        )
        return updated

    def _scrape_gdp_publications(self):
        """Scrape the NISR GDP publications page for latest data."""
        resp = self._fetch_page(NISR_GDP_URL)
        if not resp:
            return False

        soup = BeautifulSoup(resp.text, "lxml")
        text = soup.get_text()

        # Look for GDP growth patterns
        pattern = re.compile(
            r"(?:GDP|economy)\s+(?:grew|growth|expanded)\s+(?:by\s+)?(\d+\.?\d*)\s*%"
            r".*?(?:Q[1-4]|(?:first|second|third|fourth)\s+quarter)\s+(?:of\s+)?(\d{4})",
            re.IGNORECASE | re.DOTALL,
        )

        found = False
        for match in pattern.finditer(text):
            rate = float(match.group(1))
            year = int(match.group(2))

            # Determine quarter
            context = match.group(0).lower()
            quarter = None
            for q_name, q_val in [
                ("first", "Q1"), ("q1", "Q1"),
                ("second", "Q2"), ("q2", "Q2"),
                ("third", "Q3"), ("q3", "Q3"),
                ("fourth", "Q4"), ("q4", "Q4"),
            ]:
                if q_name in context:
                    quarter = q_val
                    break

            if quarter and 0 < rate < 30 and 2018 <= year <= 2030:
                self.db.upsert_gdp(year, quarter, growth_rate=rate)
                logger.info(f"Scraped GDP {year} {quarter}: {rate}%")
                found = True

        return found

    def _scrape_gdp_pdfs(self):
        """Try to fetch and parse GDP report PDFs."""
        # Known PDF patterns for NISR GDP reports
        quarters = [
            ("2025", "Q3", "third-quarter-2025"),
            ("2025", "Q2", "second-quarter-2025"),
            ("2025", "Q1", "first-quarter-2025"),
        ]

        for year, quarter, slug in quarters:
            url = (
                f"{NISR_BASE_URL}/sites/default/files/documents/"
                f"GDP_{slug}.pdf"
            )
            text = self._fetch_pdf(url)
            if not text:
                continue

            # Extract growth rate
            pattern = re.compile(
                r"(?:real\s+)?GDP\s+growth\s+(?:rate\s+)?(?:of\s+)?(\d+\.?\d*)\s*%",
                re.IGNORECASE,
            )
            match = pattern.search(text)
            if match:
                rate = float(match.group(1))
                if 0 < rate < 30:
                    self.db.upsert_gdp(int(year), quarter, growth_rate=rate)
                    logger.info(f"Extracted GDP {year} {quarter} from PDF: {rate}%")
                    return True

        return False

    def _ensure_gdp_baseline(self):
        """Load known baseline GDP data from verified NISR publications."""
        logger.info("Loading baseline GDP data...")

        # Historical GDP data from NISR reports
        baseline = [
            # (year, quarter, growth_rate, gdp_current_prices_billions,
            #  agri_growth, ind_growth, svc_growth, agri_share, ind_share, svc_share)
            (2019, "Q1", 7.0, None, 3.0, 13.0, 7.0, 27.0, 19.0, 47.0),
            (2019, "Q2", 12.2, None, 2.0, 18.0, 13.0, 23.0, 20.0, 48.0),
            (2019, "Q3", 11.9, None, 5.0, 21.0, 10.0, 27.0, 20.0, 46.0),
            (2019, "Q4", 8.0, None, 5.0, 9.0, 9.0, 26.0, 19.0, 47.0),
            (2020, "Q1", 3.6, None, 1.0, 5.0, 4.0, 28.0, 20.0, 45.0),
            (2020, "Q2", -12.4, None, -1.0, -19.0, -14.0, 29.0, 17.0, 44.0),
            (2020, "Q3", -3.6, None, 2.0, -7.0, -4.0, 30.0, 19.0, 44.0),
            (2020, "Q4", 1.0, None, 0.0, 2.0, 2.0, 27.0, 19.0, 46.0),
            (2021, "Q1", 3.3, None, 7.0, 4.0, 1.0, 29.0, 20.0, 44.0),
            (2021, "Q2", 20.6, None, 5.0, 36.0, 22.0, 23.0, 20.0, 48.0),
            (2021, "Q3", 11.0, None, 2.0, 15.0, 13.0, 27.0, 20.0, 46.0),
            (2021, "Q4", 9.6, None, 0.0, 14.0, 11.0, 25.0, 20.0, 47.0),
            (2022, "Q1", 7.1, None, 1.0, 11.0, 8.0, 27.0, 20.0, 46.0),
            (2022, "Q2", 7.5, None, 2.0, 11.0, 8.0, 23.0, 21.0, 48.0),
            (2022, "Q3", 8.8, None, 2.0, 18.0, 8.0, 26.0, 21.0, 46.0),
            (2022, "Q4", 8.3, None, 0.0, 12.0, 10.0, 24.0, 21.0, 47.0),
            (2023, "Q1", 9.2, None, 1.0, 15.0, 10.0, 25.0, 22.0, 46.0),
            (2023, "Q2", 7.7, None, 3.0, 11.0, 8.0, 23.0, 21.0, 48.0),
            (2023, "Q3", 7.0, None, 2.0, 7.0, 9.0, 26.0, 20.0, 47.0),
            (2023, "Q4", 8.4, None, 2.0, 13.0, 9.0, 24.0, 21.0, 47.0),
            (2024, "Q1", 9.7, 4486, 4.0, 17.0, 9.0, 24.0, 23.0, 46.0),
            (2024, "Q2", 10.1, None, 4.0, 16.0, 10.0, 22.0, 23.0, 47.0),
            (2024, "Q3", 8.3, 4659, 3.0, 13.0, 8.0, 25.0, 22.0, 46.0),
            (2024, "Q4", 7.5, None, 2.0, 9.0, 9.0, 24.0, 22.0, 47.0),
            (2025, "Q1", 6.5, 5255, 2.0, 9.0, 9.0, 24.0, 23.0, 46.0),
            (2025, "Q2", 7.8, None, 3.0, 10.0, 9.0, 23.0, 23.0, 47.0),
            (2025, "Q3", 11.8, 5525, 10.0, 17.0, 10.0, 24.0, 23.0, 46.0),
        ]

        for row in baseline:
            year, quarter, growth, gdp_cp = row[0], row[1], row[2], row[3]
            kwargs = {
                "growth_rate": growth,
                "agriculture_growth": row[4],
                "industry_growth": row[5],
                "services_growth": row[6],
                "agriculture_share": row[7],
                "industry_share": row[8],
                "services_share": row[9],
            }
            if gdp_cp:
                kwargs["gdp_current_prices"] = gdp_cp
            self.db.upsert_gdp(year, quarter, **kwargs)

    # ── CPI / Inflation ─────────────────────────────────────────────────

    def scrape_inflation(self):
        """Scrape CPI/Inflation data from NISR."""
        logger.info("Scraping NISR inflation/CPI data...")
        updated = False

        try:
            updated = self._scrape_cpi_publications()
        except Exception as e:
            logger.warning(f"NISR CPI page scrape failed: {e}")

        if not updated:
            self._ensure_inflation_baseline()

        self.db.log_scrape(
            "NISR", "inflation",
            "success" if updated else "baseline",
            "Scraped live data" if updated else "Using baseline data",
        )
        return updated

    def _scrape_cpi_publications(self):
        """Scrape NISR CPI publications page."""
        resp = self._fetch_page(NISR_CPI_URL)
        if not resp:
            return False

        soup = BeautifulSoup(resp.text, "lxml")

        # Look for links to monthly CPI reports
        links = soup.find_all("a", href=True)
        cpi_links = [
            a for a in links
            if "cpi" in a.get("href", "").lower()
            or "consumer-price" in a.get("href", "").lower()
        ]

        if not cpi_links:
            return False

        # Try to extract data from the most recent CPI report
        for link in cpi_links[:3]:
            href = link["href"]
            if not href.startswith("http"):
                href = NISR_BASE_URL + href

            if href.endswith(".pdf"):
                text = self._fetch_pdf(href)
            else:
                page_resp = self._fetch_page(href)
                if not page_resp:
                    continue
                text = BeautifulSoup(page_resp.text, "lxml").get_text()

            if not text:
                continue

            # Extract annual inflation rate
            pattern = re.compile(
                r"(\d+\.?\d*)\s*(?:percent|%)\s+(?:on\s+)?(?:an?\s+)?annual\s+basis",
                re.IGNORECASE,
            )
            match = pattern.search(text)
            if match:
                rate = float(match.group(1))
                if 0 < rate < 50:
                    # Try to identify month and year from text
                    month_pattern = re.compile(
                        r"(January|February|March|April|May|June|July|August|"
                        r"September|October|November|December)\s+(\d{4})",
                        re.IGNORECASE,
                    )
                    m = month_pattern.search(text)
                    if m:
                        month_names = {
                            "january": 1, "february": 2, "march": 3,
                            "april": 4, "may": 5, "june": 6,
                            "july": 7, "august": 8, "september": 9,
                            "october": 10, "november": 11, "december": 12,
                        }
                        month = month_names[m.group(1).lower()]
                        year = int(m.group(2))
                        self.db.upsert_inflation(
                            year, month, annual_rate=rate
                        )
                        logger.info(
                            f"Scraped CPI {year}-{month:02d}: {rate}%"
                        )
                        return True

        return False

    def _ensure_inflation_baseline(self):
        """Load known baseline CPI/Inflation data from NISR publications."""
        logger.info("Loading baseline inflation data...")

        # Monthly CPI data from NISR (annual inflation rate y-o-y)
        baseline = [
            # (year, month, annual_rate, monthly_rate, annual_avg, food_ann, cpi_index)
            (2023, 1, 20.7, 3.2, None, 37.2, None),
            (2023, 2, 21.7, 2.2, None, 38.4, None),
            (2023, 3, 21.7, 1.3, None, 36.6, None),
            (2023, 4, 21.3, 0.3, None, 35.8, None),
            (2023, 5, 16.7, -0.8, None, 26.2, None),
            (2023, 6, 13.9, -0.3, None, 21.2, None),
            (2023, 7, 10.3, -0.2, None, 13.5, None),
            (2023, 8, 8.3, -0.7, None, 9.7, None),
            (2023, 9, 7.4, 0.3, None, 7.6, None),
            (2023, 10, 8.9, 2.1, None, 10.5, None),
            (2023, 11, 7.4, -0.1, None, 7.0, None),
            (2023, 12, 4.8, -0.9, 14.0, 2.3, None),
            (2024, 1, 2.8, -0.1, None, -1.4, None),
            (2024, 2, 1.2, 0.0, None, -5.1, None),
            (2024, 3, 1.0, -0.2, None, -5.2, None),
            (2024, 4, 2.6, 1.1, None, -1.7, None),
            (2024, 5, 4.3, 0.6, None, 3.7, None),
            (2024, 6, 4.1, -1.3, None, 3.2, None),
            (2024, 7, 5.7, 0.5, None, 7.3, None),
            (2024, 8, 6.7, 0.2, None, 9.2, None),
            (2024, 9, 6.0, -0.6, None, 7.2, None),
            (2024, 10, 4.0, -0.1, None, 2.2, None),
            (2024, 11, 5.4, 1.1, None, 5.8, None),
            (2024, 12, 7.0, 1.5, 4.8, 10.2, None),
            (2025, 1, 5.6, -1.1, 4.9, 6.6, None),
            (2025, 2, 6.3, 0.7, 5.1, 7.5, None),
            (2025, 3, 6.5, 1.3, 5.3, 7.8, None),
            (2025, 4, 6.3, 1.2, 5.4, 7.9, None),
            (2025, 5, 6.9, 0.2, 5.7, 8.3, None),
            (2025, 6, 7.0, -0.5, 5.8, 8.7, None),
            (2025, 7, 7.2, 0.3, 5.9, 9.0, None),
            (2025, 8, 6.8, -0.2, 6.1, 8.1, None),
            (2025, 9, 6.5, 0.1, 6.2, 7.5, None),
            (2025, 10, 6.1, -0.3, 6.3, 6.8, 213.20),
            (2025, 11, 5.8, -0.1, 6.3, 6.2, 212.90),
        ]

        for row in baseline:
            year, month, annual, monthly, avg, food, cpi = row
            kwargs = {"annual_rate": annual, "monthly_rate": monthly}
            if avg:
                kwargs["annual_average"] = avg
            if food:
                kwargs["food_annual"] = food
            if cpi:
                kwargs["cpi_index"] = cpi
            self.db.upsert_inflation(year, month, **kwargs)

    # ── Employment ───────────────────────────────────────────────────────

    def scrape_employment(self):
        """Scrape employment/labour force data from NISR."""
        logger.info("Scraping NISR employment data...")
        updated = False

        try:
            updated = self._scrape_lfs_publications()
        except Exception as e:
            logger.warning(f"NISR LFS page scrape failed: {e}")

        if not updated:
            self._ensure_employment_baseline()

        self.db.log_scrape(
            "NISR", "employment",
            "success" if updated else "baseline",
            "Scraped live data" if updated else "Using baseline data",
        )
        return updated

    def _scrape_lfs_publications(self):
        """Scrape NISR Labour Force Survey publications page."""
        resp = self._fetch_page(NISR_LFS_URL)
        if not resp:
            return False

        soup = BeautifulSoup(resp.text, "lxml")
        text = soup.get_text()

        # Look for unemployment rate patterns
        pattern = re.compile(
            r"unemployment\s+rate\s+(?:stood\s+at|was)\s+(\d+\.?\d*)\s*%",
            re.IGNORECASE,
        )

        found = False
        for match in pattern.finditer(text):
            rate = float(match.group(1))
            if 0 < rate < 50:
                # Try to determine the quarter context
                context_start = max(0, match.start() - 200)
                context = text[context_start : match.end() + 100].lower()

                quarter = None
                year = None
                for q_keyword, q_val in [
                    ("q1", "Q1"), ("february", "Q1"), ("first quarter", "Q1"),
                    ("q2", "Q2"), ("may", "Q2"), ("second quarter", "Q2"),
                    ("q3", "Q3"), ("august", "Q3"), ("third quarter", "Q3"),
                    ("q4", "Q4"), ("november", "Q4"), ("fourth quarter", "Q4"),
                ]:
                    if q_keyword in context:
                        quarter = q_val
                        break

                year_match = re.search(r"20(2[0-9])", context)
                if year_match:
                    year = int("20" + year_match.group(1))

                if quarter and year:
                    self.db.upsert_employment(
                        year, quarter, unemployment_rate=rate
                    )
                    logger.info(
                        f"Scraped unemployment {year} {quarter}: {rate}%"
                    )
                    found = True

        return found

    def _ensure_employment_baseline(self):
        """Load known baseline employment data from NISR Labour Force Surveys."""
        logger.info("Loading baseline employment data...")

        # Quarterly LFS data
        baseline = [
            # (year, quarter, working_age_pop_M, employed_M, unemployed_K,
            #  out_of_lf_M, unemp_rate, lfp_rate, female_unemp, male_unemp,
            #  youth_unemp, underutil_rate)
            (2020, "Q1", 7.3, 3.5, 930, 2.9, 13.1, 60.5, 15.2, 11.3, 16.0, 59.0),
            (2020, "Q2", 7.3, 2.8, 830, 3.7, 22.8, 49.7, 25.3, 20.4, 26.0, 68.0),
            (2021, "Q1", 7.5, 3.5, 600, 3.3, 14.7, 55.4, 17.2, 12.5, 18.0, 62.0),
            (2021, "Q2", 7.6, 3.7, 700, 3.2, 15.8, 57.9, 18.0, 13.8, 19.2, 60.0),
            (2021, "Q3", 7.6, 4.1, 680, 2.8, 14.2, 62.8, 16.5, 12.1, 17.5, 58.0),
            (2021, "Q4", 7.7, 3.9, 670, 3.1, 14.5, 59.8, 16.8, 12.4, 17.8, 59.0),
            (2022, "Q1", 7.8, 3.7, 660, 3.4, 15.0, 56.0, 17.5, 12.7, 18.2, 60.5),
            (2022, "Q2", 7.8, 4.0, 700, 3.1, 14.8, 60.2, 17.0, 12.8, 17.8, 58.0),
            (2022, "Q3", 7.9, 4.2, 710, 3.0, 14.4, 62.0, 16.8, 12.2, 17.5, 57.5),
            (2022, "Q4", 7.9, 4.0, 690, 3.2, 14.6, 59.5, 16.9, 12.5, 17.6, 58.5),
            (2023, "Q1", 8.0, 3.8, 650, 3.5, 14.6, 56.2, 17.0, 12.4, 17.5, 59.0),
            (2023, "Q2", 8.1, 4.1, 780, 3.2, 15.8, 60.2, 18.2, 13.6, 19.0, 59.5),
            (2023, "Q3", 8.1, 4.3, 770, 3.0, 15.2, 62.5, 17.8, 12.8, 18.5, 58.0),
            (2023, "Q4", 8.2, 4.1, 750, 3.3, 14.7, 59.3, 17.0, 12.6, 17.8, 58.5),
            (2024, "Q1", 8.3, 4.3, 640, 3.3, 12.9, 59.8, 14.8, 11.2, 15.5, 56.0),
            (2024, "Q2", 8.3, 4.2, 860, 3.2, 16.8, 61.3, 19.2, 14.6, 20.0, 60.5),
            (2024, "Q3", 8.4, 4.4, 810, 3.1, 15.3, 62.4, 18.0, 12.9, 18.5, 58.6),
            (2024, "Q4", 8.4, 4.3, 760, 3.3, 14.7, 60.1, 17.0, 12.5, 17.8, 58.0),
            (2025, "Q1", 8.4, 4.7, 593, 3.1, 11.1, 63.0, 12.5, 9.9, 13.6, 53.7),
            (2025, "Q2", 8.5, 4.5, 710, 3.2, 13.4, 62.2, 15.3, 11.8, 15.4, 57.1),
            (2025, "Q3", 8.6, 4.9, 754, 2.9, 13.4, 65.8, 15.9, 11.2, None, 56.7),
            (2025, "Q4", 8.6, 4.9, 646, 3.1, 11.7, None, None, None, None, None),
        ]

        for row in baseline:
            year, quarter = row[0], row[1]
            kwargs = {
                "working_age_population": row[2],
                "employed": row[3],
                "unemployed": row[4] / 1000 if row[4] and row[4] > 100 else row[4],
                "out_of_labour_force": row[5],
                "unemployment_rate": row[6],
                "labour_force_participation": row[7],
            }
            if row[8] is not None:
                kwargs["female_unemployment"] = row[8]
            if row[9] is not None:
                kwargs["male_unemployment"] = row[9]
            if row[10] is not None:
                kwargs["youth_unemployment"] = row[10]
            if row[11] is not None:
                kwargs["underutilization_rate"] = row[11]
            self.db.upsert_employment(year, quarter, **kwargs)

    # ── Run All ──────────────────────────────────────────────────────────

    def scrape_all(self):
        """Run all NISR scrapers."""
        results = {}
        results["gdp"] = self.scrape_gdp()
        results["inflation"] = self.scrape_inflation()
        results["employment"] = self.scrape_employment()
        return results
