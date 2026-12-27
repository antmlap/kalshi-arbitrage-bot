"""
Kalshi API Client

A client for interacting with the Kalshi prediction market API.
Handles public quote requests and rate limiting.

Features:
- Automatic rate limiting to avoid API throttling
- Public REST requests without account credentials
- Error handling and retry logic
"""
import os
import requests
import time
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()


class KalshiClient:
    """Client for interacting with Kalshi API."""
    
    def __init__(self):
        self.base_url = os.getenv("KALSHI_API_BASE_URL", "https://api.elections.kalshi.com/trade-api/v2")
        self.session = requests.Session()
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = float(os.getenv("API_MIN_INTERVAL", "0.1"))  # 100ms between requests
        self.request_count = 0
        self.rate_limit_reset_time = 0
        
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict:
        """Fetch public quotes with timeouts and at most one rate-limit retry."""
        if method != "GET" or endpoint.startswith("/portfolio"):
            raise NotImplementedError("Authenticated endpoints are unavailable in this client")
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        kwargs.setdefault("timeout", (5, 15))

        for _ in range(2):
            next_request = max(
                self.last_request_time + self.min_request_interval,
                self.rate_limit_reset_time,
            )
            delay = next_request - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self.last_request_time = time.monotonic()
            self.request_count += 1
            response = self.session.request(method, url, **kwargs)
            if response.status_code != 429:
                break
            try:
                wait = max(0, int(response.headers.get("Retry-After", "60")))
            except ValueError:
                wait = 60
            self.rate_limit_reset_time = time.monotonic() + wait

        response.raise_for_status()
        return response.json()

    def get_markets(self, limit: int = 100, status: str = "open") -> List[Dict]:
        """
        Fetch active markets from Kalshi.
        
        Args:
            limit: Maximum number of markets to return
            status: Market status filter (e.g., 'open', 'closed')
        
        Returns:
            List of market dictionaries
        """
        try:
            response = self._make_request(
                "GET",
                "/markets",
                params={"limit": limit, "status": status}
            )
            return response.get("markets", [])
        except Exception as e:
            print(f"Error fetching markets: {e}")
            return []
    
    def get_market(self, market_ticker: str) -> Optional[Dict]:
        """
        Get detailed information about a specific market.
        
        Args:
            market_ticker: The ticker symbol for the market
        
        Returns:
            Market dictionary with full details
        """
        try:
            response = self._make_request("GET", f"/markets/{market_ticker}")
            return response.get("market")
        except Exception as e:
            print(f"Error fetching market {market_ticker}: {e}")
            return None
    
    def get_market_orderbook(self, market_ticker: str) -> Optional[Dict]:
        """
        Get the orderbook for a market.
        
        Args:
            market_ticker: The ticker symbol for the market
        
        Returns:
            Orderbook data with bids and asks
        """
        try:
            response = self._make_request("GET", f"/markets/{market_ticker}/orderbook")
            return response
        except Exception as e:
            print(f"Error fetching orderbook for {market_ticker}: {e}")
            return None
    
    def get_portfolio(self) -> Optional[Dict]:
        """Get current portfolio information."""
        try:
            response = self._make_request("GET", "/portfolio")
            return response
        except Exception as e:
            print(f"Error fetching portfolio: {e}")
            return None
    
    def place_order(self, market_ticker: str, side: str, action: str, 
                   count: int, price: int, order_type: str = "limit") -> Optional[Dict]:
        """
        Place an order on Kalshi.
        
        Args:
            market_ticker: The ticker symbol for the market
            side: 'yes' or 'no'
            action: 'buy' or 'sell'
            count: Number of contracts
            price: Price in cents (0-100)
            order_type: 'limit' or 'market'
        
        Returns:
            Order response dictionary
        """
        try:
            payload = {
                "ticker": market_ticker,
                "side": side,
                "action": action,
                "count": count,
                "price": price,
                "type": order_type
            }
            response = self._make_request("POST", "/portfolio/orders", json=payload)
            return response
        except Exception as e:
            print(f"Error placing order: {e}")
            return None

