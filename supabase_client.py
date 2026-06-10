"""
supabase_client.py
------------------
Creates and returns the Supabase Python client.
All database + auth calls go through this client.
"""

from functools import lru_cache

# supabase-py v2 provides `create_client`, but import paths can differ
# across environments; keep this import resilient.
try:
    from supabase import create_client
except ImportError:  # pragma: no cover
    from supabase.client import create_client


# supabase-py v2 does not export `Client` as an importable symbol.
# We only use it for type hints, so we import it safely.
from typing import Any, TYPE_CHECKING

from config import Config


if TYPE_CHECKING:
    # Only for type hints; avoids runtime import issues.
    from supabase import Client



@lru_cache(maxsize=1)
def get_supabase():

    """
    Build a single Supabase client for the whole app.
    Cached so we do not create a new connection on every request.
    """
    if not Config.SUPABASE_URL or not Config.SUPABASE_ANON_KEY:
        raise RuntimeError(
            "Supabase is not configured. Copy .env.example to .env and add your keys."
        )

    return create_client(Config.SUPABASE_URL, Config.SUPABASE_ANON_KEY)


def restore_user_session(supabase: Any, access_token: str, refresh_token: str) -> None:

    """
    After login, Flask stores tokens in the browser session cookie.
    Before DB calls that need the logged-in user, we restore Supabase auth.
    """
    if access_token and refresh_token:
        supabase.auth.set_session(access_token, refresh_token)
