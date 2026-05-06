#!/usr/bin/env python3
"""
AAO Contact API Service
Fetches AAO (Assistant Accounts Officer) contact details
"""

import os
import requests
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

AAO_API_URL = os.getenv("AAO_API_URL")
AAO_API_KEY = os.getenv("AAO_API_KEY")


def get_aao_contact(usc: str) -> Optional[Dict[str, Any]]:
    """
    Get AAO contact details for a given USC number
    
    Args:
        usc: USC number (9 digits)
    
    Returns:
        Dictionary with AAO contact details or None if failed
    """
    if not AAO_API_URL or not AAO_API_KEY:
        print("[AAO_API] API URL or Key not configured")
        return None
    
    try:
        headers = {
            "X-API-Key": AAO_API_KEY,  # Use X-API-Key header like Consumer API
            "Accept": "application/json"
        }
        
        # Try with USC as path parameter
        url = f"{AAO_API_URL}/{usc}"
        print(f"[AAO_API] Calling: {url}")
        print(f"[AAO_API] Headers: {headers}")
        
        response = requests.get(
            url,
            headers=headers,
            timeout=10,
            verify=False  # Disable SSL verification for internal API
        )
        
        print(f"[AAO_API] Response Status: {response.status_code}")
        print(f"[AAO_API] Response Body: {response.text[:200]}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"[AAO_API] Success for USC {usc}")
            return {
                "ukscno": data.get("ukscno", "N/A"),
                "circle_name": data.get("circle_name", "N/A"),
                "ero_name": data.get("ero_name", "N/A"),
                "aao_cell": data.get("aao_cell", "N/A")
            }
        else:
            print(f"[AAO_API] Error: Status {response.status_code}")
            return None
    
    except Exception as e:
        print(f"[AAO_API] Exception: {e}")
        import traceback
        traceback.print_exc()
        return None
