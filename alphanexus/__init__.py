import logging
from .client import Client
from .exceptions import AlphaNexusError, AuthenticationError, APIConnectionError, BacktestTimeoutError
from .models import AssetData, PositionTarget, VectorizedResult

# Global default client instance for ease of use
_default_client = Client()

def login(email: str, password: str, base_url: str = "https://alpha-nexus.the20.sg"):
    """Convenience method to login using the default global client."""
    _default_client.base_url = base_url.rstrip('/')
    return _default_client.login(email, password)

def init(token: str, base_url: str = "https://alpha-nexus.the20.sg"):
    """Convenience method to initialize the default global client with a session token."""
    _default_client.base_url = base_url.rstrip('/')
    _default_client.token = token
    return _default_client.verify()

def get_default_client() -> Client:
    """Returns the globally initialized Client instance."""
    return _default_client

def profile() -> dict:
    """Fetch the authenticated user's profile, plan, and access rank."""
    return _default_client.profile()

def rank() -> int:
    """Return the authenticated user's access rank (1 or 2)."""
    return _default_client.rank()

def ws_ticket() -> dict:
    """Request a short-lived WebSocket ticket for the live feed (Rank 2 only)."""
    return _default_client.ws_ticket()

# Set up null handler to avoid 'No handler found' warnings
logging.getLogger("alphanexus").addHandler(logging.NullHandler())

__all__ = [
    "Client",
    "login",
    "init",
    "get_default_client",
    "profile",
    "rank",
    "ws_ticket",
    "AssetData",
    "PositionTarget",
    "VectorizedResult",
    "AlphaNexusError",
    "AuthenticationError",
    "APIConnectionError",
    "BacktestTimeoutError"
]
