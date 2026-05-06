#!/usr/bin/env python3
"""
TGSPDCL Consumer API Service
=============================
Handles consumer details API calls to TGSPDCL backend.

API:
- getConsumerDetails - Retrieves consumer account details for a USC

Architecture:
- Clean separation from business logic
- Proper error handling
- Timeout management
- Returns None on failure (never crashes)
- Logs errors for debugging
"""

import requests
import urllib3
from typing import Optional, Dict, Any
import os
from dotenv import load_dotenv

# Suppress SSL warnings for internal API
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

load_dotenv()

# API Configuration
CONSUMER_API_BASE_URL = os.getenv("CONSUMER_API_URL")
CONSUMER_API_KEY = os.getenv("CONSUMER_API_KEY")
API_TIMEOUT = 30  # seconds - increased for slow internal APIs


def get_consumer_details(usc: str) -> Optional[Dict[str, Any]]:
    """
    Fetch consumer details for a given USC number.
    Returns normalized data for display.
    
    Args:
        usc: 9-12 digit Unique Service Connection number
    
    Returns:
        Dict with consumer details on success
        None on failure
    """
    raw_data = get_consumer_details_raw(usc)
    if not raw_data:
        return None
    
    # Try multiple possible field names for consumer_name
    consumer_name = (
        raw_data.get('consumer_name') or 
        raw_data.get('consumername') or 
        raw_data.get('CONSUMER_NAME') or
        raw_data.get('name') or
        raw_data.get('NAME') or
        raw_data.get('consname') or
        raw_data.get('CONSNAME') or
        'N/A'
    )
    
    # Normalize response to expected format
    return {
        "usc": str(raw_data.get('ukscno', usc)),
        "consumer_name": consumer_name,
        "circle_name": raw_data.get('cirname') or raw_data.get('circle_name') or 'N/A',
        "address": raw_data.get('address') or raw_data.get('ADDRESS') or 'N/A',
        "tariff_category": f"Category {raw_data.get('cat', 'N/A')}",
        "sanctioned_load": f"{raw_data.get('load', 'N/A')} KW",
        "division": raw_data.get('divname') or raw_data.get('division_name') or 'N/A',
        "subdivision": raw_data.get('subdivname') or raw_data.get('subdivision_name') or 'N/A',
        "feeder_name": raw_data.get('feedername') or raw_data.get('feeder_name') or 'N/A',
        "mobile": raw_data.get('mobileno') or raw_data.get('mobile') or 'N/A'
    }


def get_consumer_details_raw(usc: str) -> Optional[Dict[str, Any]]:
    """
    Fetch RAW consumer details for a given USC number.
    Returns raw API response without normalization.
    
    Args:
        usc: 9-12 digit Unique Service Connection number
    
    Returns:
        Dict with raw consumer details on success
        None on failure
    
    API Details:
    - Method: GET
    - URL: {base_url}/{usc}
    - Headers: X-API-Key: {api_key}
    """
    try:
        # Validate USC format (9-12 digits)
        if not usc or len(usc) < 9 or len(usc) > 12 or not usc.isdigit():
            print(f"[CONSUMER_API] Invalid USC format: {usc}")
            return None
        
        # Construct API endpoint - USC appended to path
        url = f"{CONSUMER_API_BASE_URL}/{usc}"
        
        print(f"[CONSUMER_API] Calling {url}")
        
        # Prepare headers with API key
        headers = {
            "X-API-Key": CONSUMER_API_KEY,
            "Accept": "application/json"
        }
        
        # Make API call with timeout
        # WARNING: SSL verification disabled for internal API
        # In production, use proper SSL certificates or configure verify=True with cert path
        response = requests.get(
            url,
            headers=headers,
            timeout=API_TIMEOUT,
            verify=False  # Disable SSL verification for internal API
        )
        
        # Check HTTP status
        response.raise_for_status()
        
        # Parse JSON response
        data = response.json()
        
        print(f"[CONSUMER_API] ✅ Successfully fetched consumer details for USC: {usc}")
        print(f"[CONSUMER_API] 📋 Raw response data: {data}")
        print(f"[CONSUMER_API] 🔍 Available fields: {list(data.keys())}")
        
        # Check for consumer name in different fields
        if 'consumer_name' in data:
            print(f"[CONSUMER_API] ✓ Found 'consumer_name': {data['consumer_name']}")
        if 'name' in data:
            print(f"[CONSUMER_API] ✓ Found 'name': {data['name']}")
        if 'consname' in data:
            print(f"[CONSUMER_API] ✓ Found 'consname': {data['consname']}")
        
        return data
    
    except requests.exceptions.Timeout:
        print(f"[CONSUMER_API] Timeout while fetching consumer details for USC: {usc}")
        return None
    
    except requests.exceptions.ConnectionError:
        print(f"[CONSUMER_API] Connection error while fetching consumer details")
        return None
    
    except requests.exceptions.HTTPError as e:
        print(f"[CONSUMER_API] HTTP error: {e.response.status_code}")
        return None
    
    except ValueError as e:
        print(f"[CONSUMER_API] JSON parsing error: {e}")
        return None
    
    except Exception as e:
        print(f"[CONSUMER_API] Unexpected error in get_consumer_details: {e}")
        return None
