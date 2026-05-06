#!/usr/bin/env python3
"""
AE Contact API Service
Fetches AE (Assistant Engineer) contact details
"""

import os
import requests
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

AE_API_URL = os.getenv("AE_API_URL")
AE_API_KEY = os.getenv("AE_API_KEY")


def get_ae_contact(usc: str) -> Optional[Dict[str, Any]]:
    """
    Get AE contact details for a given USC number
    
    Args:
        usc: USC number (9 digits)
    
    Returns:
        Dictionary with AE contact details or None if failed
    """
    if not AE_API_URL or not AE_API_KEY:
        print("[AE_API] API URL or Key not configured")
        return None
    
    try:
        headers = {
            "X-API-Key": AE_API_KEY,  # Use X-API-Key header like Consumer API
            "Accept": "application/json"
        }
        
        # Try with USC as path parameter
        url = f"{AE_API_URL}/{usc}"
        print(f"[AE_API] Calling: {url}")
        print(f"[AE_API] Headers: {headers}")
        
        response = requests.get(
            url,
            headers=headers,
            timeout=10,
            verify=False  # Disable SSL verification for internal API
        )
        
        print(f"[AE_API] Response Status: {response.status_code}")
        print(f"[AE_API] Response Body: {response.text[:200]}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"[AE_API] Success for USC {usc}")
            return {
                "ukscno": data.get("ukscno", "N/A"),
                "circle_name": data.get("circle_name", "N/A"),
                "division_name": data.get("division_name", "N/A"),
                "subdivision_name": data.get("subdivision_name", "N/A"),
                "section_name": data.get("section_name", "N/A"),
                "ae_cell": data.get("ae_cell", "N/A")
            }
        else:
            print(f"[AE_API] Error: Status {response.status_code}")
            return None
    
    except Exception as e:
        print(f"[AE_API] Exception: {e}")
        import traceback
        traceback.print_exc()
        return None
