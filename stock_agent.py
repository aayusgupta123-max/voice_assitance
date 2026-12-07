"""
JARVIS Financial & Stock Market Agent
Provides real-time stock quotes, market trends, day gain/loss reports,
and market index overviews (NSE, BSE, US Markets) completely free.
"""

import datetime
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Optional, Dict, Any, Tuple

# Pre-mapped dictionary for fast spoken voice recognition
POPULAR_TICKERS = {
    # Indices
    "nifty": "^NSEI",
    "nifty 50": "^NSEI",
    "nifty fifty": "^NSEI",
    "sensex": "^BSESN",
    "bank nifty": "^NSEBANK",
    "banknifty": "^NSEBANK",
    "dow jones": "^DJI",
    "nasdaq": "^IXIC",
    "sp 500": "^GSPC",
    "s&p 500": "^GSPC",

    # Indian Equities (NSE)
    "reliance": "RELIANCE.NS",
    "reliance industries": "RELIANCE.NS",
    "tata motors": "TMCV.NS",
    "tata motors commercial": "TMCV.NS",
    "tata motors passenger": "TMPV.NS",
    "tata steel": "TATASTEEL.NS",
    "tata consultancy": "TCS.NS",
    "tcs": "TCS.NS",
    "infosys": "INFY.NS",
    "infy": "INFY.NS",
    "wipro": "WIPRO.NS",
    "hdfc": "HDFCBANK.NS",
    "hdfc bank": "HDFCBANK.NS",
    "icici": "ICICIBANK.NS",
    "icici bank": "ICICIBANK.NS",
    "sbi": "SBIN.NS",
    "state bank of india": "SBIN.NS",
    "state bank": "SBIN.NS",
    "adani": "ADANIENT.NS",
    "adani enterprises": "ADANIENT.NS",
    "adani ports": "ADANIPORTS.NS",
    "zomato": "ZOMATO.NS",
    "swiggy": "SWIGGY.NS",
    "itc": "ITC.NS",
    "maruti": "MARUTI.NS",
    "maruti suzuki": "MARUTI.NS",
    "airtel": "BHARTIARTL.NS",
    "bharti airtel": "BHARTIARTL.NS",
    "bajaj finance": "BAJFINANCE.NS",
    "l&t": "LT.NS",
    "larsent": "LT.NS",
    "larsen and toubro": "LT.NS",
    "coal india": "COALINDIA.NS",
    "vedanta": "VEDL.NS",

    # US Equities
    "apple": "AAPL",
    "tesla": "TSLA",
    "nvidia": "NVDA",
    "microsoft": "MSFT",
    "google": "GOOGL",
    "alphabet": "GOOGL",
    "amazon": "AMZN",
    "meta": "META",
    "facebook": "META",
    "netflix": "NFLX",

    # Commodities (Gold & Silver)
    "gold": "GC=F",
    "gold price": "GC=F",
    "gold rate": "GC=F",
    "gold in india": "GOLDBEES.NS",
    "indian gold": "GOLDBEES.NS",
    "gold bees": "GOLDBEES.NS",
    "silver": "SILVERBEES.NS",
    "silver price": "SILVERBEES.NS",
    "silver rate": "SILVERBEES.NS",

    # Cryptocurrencies
    "bitcoin": "BTC-INR",
    "btc": "BTC-INR",
    "bitcoin in dollars": "BTC-USD",
    "bitcoin usd": "BTC-USD",
    "crypto": "BTC-INR",
    "cryptocurrency": "BTC-INR",
    "ethereum": "ETH-INR",
    "eth": "ETH-INR",
    "solana": "SOL-INR",
    "sol": "SOL-INR",
    "dogecoin": "DOGE-USD",
    "doge": "DOGE-USD",
    "ripple": "XRP-USD",
    "xrp": "XRP-USD",
}


def _fetch_yahoo_chart(ticker: str) -> Optional[Dict[str, Any]]:
    """Fetch raw real-time market data from Yahoo Finance API without 3rd-party dependencies."""
    encoded_ticker = urllib.parse.quote(ticker.strip().upper())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded_ticker}?interval=1d&range=1d"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                result = data.get("chart", {}).get("result")
                if result and len(result) > 0:
                    return result[0]
    except Exception as e:
        print(f"[Stock Agent] Failed to fetch data for {ticker}: {e}")
    return None


def search_ticker(query: str) -> Optional[str]:
    """Search for the best-matching ticker symbol dynamically."""
    clean_q = query.strip().lower()
    if clean_q in POPULAR_TICKERS:
        return POPULAR_TICKERS[clean_q]

    for k, v in POPULAR_TICKERS.items():
        if k in clean_q or clean_q in k:
            return v

    # Fallback to search query
    try:
        url = f"https://query1.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(query)}&quotesCount=3&newsCount=0"
        headers = {"User-Agent": "Mozilla/5.0"}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                quotes = data.get("quotes", [])
                if quotes:
                    # Prefer NSE (.NS) or BSE (.BO) if available
                    for q in quotes:
                        sym = q.get("symbol", "")
                        if sym.endswith(".NS") or sym.endswith(".BO"):
                            return sym
                    return quotes[0].get("symbol")
    except Exception:
        pass

    # Default assumption: append .NS for Indian stocks if simple string
    if not query.endswith(".NS") and not query.startswith("^"):
        return f"{query.upper()}.NS"
    return query.upper()


def get_stock_data(query: str) -> Optional[Dict[str, Any]]:
    """Parse and return clean real-time metrics for a given stock or index."""
    ticker = search_ticker(query)
    if not ticker:
        return None

    raw = _fetch_yahoo_chart(ticker)
    if not raw:
        # If .NS failed, retry pure US ticker
        if ticker.endswith(".NS"):
            base_sym = ticker[:-3]
            raw = _fetch_yahoo_chart(base_sym)
            if raw:
                ticker = base_sym

    if not raw:
        return None

    meta = raw.get("meta", {})
    currency = meta.get("currency", "INR")
    curr_sym = "₹" if currency in ["INR", "INR"] else ("$" if currency == "USD" else currency + " ")

    current_price = meta.get("regularMarketPrice")
    prev_close = meta.get("previousClose") or meta.get("chartPreviousClose")
    day_high = meta.get("regularMarketDayHigh")
    day_low = meta.get("regularMarketDayLow")

    if current_price is None and prev_close is not None:
        current_price = prev_close

    if current_price is None:
        return None

    change = (current_price - prev_close) if prev_close else 0.0
    pct_change = (change / prev_close * 100.0) if prev_close else 0.0

    return {
        "ticker": ticker,
        "name": meta.get("shortName") or meta.get("symbol") or ticker,
        "currency_symbol": curr_sym,
        "current_price": round(current_price, 2),
        "prev_close": round(prev_close, 2) if prev_close else None,
        "change": round(change, 2),
        "pct_change": round(pct_change, 2),
        "day_high": round(day_high, 2) if day_high else None,
        "day_low": round(day_low, 2) if day_low else None,
        "is_up": change >= 0,
    }


def get_market_overview() -> str:
    """Generate a high-level briefing on the current state of Nifty 50 and Sensex."""
    nifty = get_stock_data("^NSEI")
    sensex = get_stock_data("^BSESN")

    reports = []
    if nifty:
        sign = "+" if nifty["is_up"] else ""
        action = "advancing" if nifty["is_up"] else "declining"
        reports.append(
            f"NIFTY 50 is at {nifty['current_price']:,}, {action} {sign}{nifty['change']} points ({sign}{nifty['pct_change']}%)"
        )
    if sensex:
        sign = "+" if sensex["is_up"] else ""
        action = "up" if sensex["is_up"] else "down"
        reports.append(
            f"SENSEX is trading at {sensex['current_price']:,}, {action} {sign}{sensex['change']} points ({sign}{sensex['pct_change']}%)"
        )

    if reports:
        summary = ". ".join(reports)
        sentiment = "Bullish momentum is currently dominant" if (nifty and nifty["is_up"]) else "Market is under selling pressure today"
        return f"Market Intelligence Briefing, Sir: {summary}. Overall, {sentiment}."

    return "Market indices are currently updating, sir. Please check back in a few moments."


def get_stock_report(company_or_ticker: str) -> str:
    """Generate a crisp, professional stock report for JARVIS speech."""
    data = get_stock_data(company_or_ticker)
    if not data:
        return f"I couldn't locate reliable real-time market data for '{company_or_ticker}', Sir. Please verify the stock symbol."

    sym = data["currency_symbol"]
    price = f"{sym}{data['current_price']:,}"
    direction = "up" if data["is_up"] else "down"
    abs_change = f"{sym}{abs(data['change']):,}"
    pct = abs(data["pct_change"])

    report = (
        f"{data['name']} is currently trading at {price}, "
        f"{direction} {abs_change} or {pct}% today."
    )

    if data["day_high"] and data["day_low"]:
        report += f" Day range has fluctuated between {sym}{data['day_low']:,} and {sym}{data['day_high']:,}."

    # Technical momentum interpretation
    if pct > 3.0:
        tone = "showing strong bullish breakout momentum" if data["is_up"] else "experiencing heavy aggressive selloff"
    elif pct > 1.0:
        tone = "demonstrating solid positive sentiment" if data["is_up"] else "facing moderate downward correction"
    else:
        tone = "consolidating within a steady neutral range"

    report += f" The stock is currently {tone}, Sir."
    return report


def get_indian_market_news(target: str = "") -> str:
    """Fetch live real-time Indian stock market headlines directly from Indian financial sources."""
    now_ist = datetime.datetime.now()
    date_str = now_ist.strftime("%A, %d %B %Y")

    topic_query = f"{target} Indian stock market share news" if target else "Indian stock market share market NSE BSE"
    encoded_query = urllib.parse.quote(f"{topic_query} when:1d")
    url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-IN&gl=IN&ceid=IN:en"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as resp:
            tree = ET.fromstring(resp.read())
            items = tree.findall(".//item")[:3]
            headlines = []
            for item in items:
                title_elem = item.find("title")
                if title_elem is not None and title_elem.text:
                    clean_title = title_elem.text.strip()
                    # Strip source suffix if present (e.g. " - The Times of India")
                    if " - " in clean_title:
                        clean_title = clean_title.rsplit(" - ", 1)[0]
                    headlines.append(clean_title)

            if headlines:
                bulletin = ". ".join(headlines)
                intro = f"Indian Financial Intelligence for {date_str}, Sir: "
                return f"{intro}{bulletin}."
    except Exception as e:
        print(f"[Stock News Error] {e}")

    return f"I could not retrieve live Indian market news feeds for {date_str}, Sir. The financial telemetries are refreshing."


def handle_stock_command(text: str) -> Tuple[bool, str]:
    """Identify if the user is asking about stock prices, market reports, or financial assets."""
    t = text.lower().strip()

    # 1. Market News Triggers (India specific)
    news_triggers = [
        "market news", "share market news", "stock market news", "stock news",
        "today's news", "business news", "financial news", "today news about market",
        "news about the market", "latest market news", "news on share market"
    ]
    if any(n in t for n in news_triggers):
        # Check if user asked about news for a specific stock (e.g. "news about Reliance")
        target_co = ""
        for p in ["news about ", "news on ", "news for "]:
            if p in t:
                target_co = t.split(p)[-1].replace("stock", "").replace("share", "").strip()
                break
        return True, get_indian_market_news(target_co)

    # 2. Market Overview / Sensex / Nifty general questions
    market_triggers = [
        "market report", "share market report", "stock market report",
        "how is the market", "market status", "today's market",
        "nifty status", "sensex status", "market overview", "stock market update"
    ]
    if any(m in t for m in market_triggers) or t in ["market", "share market", "stocks"]:
        return True, get_market_overview()

    # 3. Specific Stock, Crypto & Commodity Queries
    stock_triggers = [
        "stock price of ", "share price of ", "price of stock ", "price of share ",
        "check stock ", "stock report for ", "report on stock ", "how is stock ",
        "stock price ", "share price ", "what is the price of ", "what is the share price of ",
        "what is the stock price of ", "quote for ", "price of ", "rate of ", "price of ",
        "what is the rate of ", "what is the price of "
    ]
    
    for trig in stock_triggers:
        if trig in t:
            company = t.replace(trig, "").strip()
            # Clean up common fillers
            for w in [
                "what is the", "what is", "tell me the", "tell me", "check the", "check",
                "today", "right now", "currently", "stock", "share", "please", "price", "of"
            ]:
                # Remove whole words
                company = (" " + company + " ").replace(" " + w + " ", " ").strip()
            if company:
                return True, get_stock_report(company)

    # 3. Direct ticker or "is X up or down"
    if "up or down" in t or "going up" in t or "going down" in t or "falling" in t or "rising" in t:
        cleaned = (
            t.replace("is", "").replace("up or down", "").replace("going up", "")
            .replace("going down", "").replace("falling", "").replace("rising", "")
            .replace("stock", "").replace("share", "").strip()
        )
        if cleaned:
            return True, get_stock_report(cleaned)

    # 4. Check against known popular tickers directly (e.g. "Reliance stock", "Tata Motors share", "Bitcoin price")
    for name in POPULAR_TICKERS:
        if (
            f"{name} stock" in t or f"{name} share" in t or f"price of {name}" in t
            or f"{name} price" in t or f"{name} rate" in t or f"rate of {name}" in t
            or t == name
        ):
            return True, get_stock_report(name)

    return False, ""
