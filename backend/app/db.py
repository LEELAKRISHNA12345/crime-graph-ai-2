"""
Supabase client initialization for CrimeGraph AI.

Creates Supabase client using SUPABASE_URL and SUPABASE_ANON_KEY from config.py.
Under no circumstances is the service role key used in normal request paths.
"""

from __future__ import annotations

import logging
from typing import Optional
from supabase import Client, create_client

try:
    from config import SUPABASE_URL, SUPABASE_ANON_KEY
except ImportError:
    from backend.app.config import SUPABASE_URL, SUPABASE_ANON_KEY

logger = logging.getLogger(__name__)

if not SUPABASE_URL or not SUPABASE_ANON_KEY:
    logger.warning("SUPABASE_URL or SUPABASE_ANON_KEY is not set.")

# Standard Supabase client using the public anon key only
supabase: Client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)


def get_db(token: Optional[str] = None) -> Client:
    """
    Return a Supabase client.
    
    If an auth bearer token is provided, returns an authenticated client instance
    so Row Level Security (RLS) policies are evaluated in PostgreSQL under the user's auth.uid().
    Never uses the service role key.
    """
    if token:
        user_client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
        user_client.postgrest.auth(token)
        return user_client
    return supabase


def get_supabase_client(token: Optional[str] = None) -> Client:
    """Alias for get_db."""
    return get_db(token)
