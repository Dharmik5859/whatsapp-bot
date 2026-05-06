#!/usr/bin/env python3
"""
TGSPDCL Feeder API Service
===========================
Handles feeder and AE contact details API calls to TGSPDCL backend.

API:
- getFeederDetails - Retrieves feeder and AE contact information

Architecture:
- Clean separation from business logic
- Proper error handling
- Timeout management
- Returns None on failure (never crashes)
- Logs errors for debugging
- Accepts either location OR USC as input
- Uses SOAP protocol with zeep library
"""

from zeep import Client
from zeep.transports import Transport
from requests import Session
from typing import Optional, Dict, Any
import os
import json
from dotenv import load_dotenv

load_dotenv()

# API Configuration
# Note: Both Billing and Feeder use the same WSDL endpoint
FEEDER_SOAP_URL = os.getenv("FEEDER_SOAP_URL")
FEEDER_USERNAME = os.getenv("FEEDER_USERNAME")
FEEDER_PASSWORD = os.getenv("FEEDER_PASSWORD")
API_TIMEOUT = 30  # seconds (SOAP can be slower)


def get_feeder_details(usc: Optional[str] = None, location: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Fetch feeder and AE contact details using SOAP API.
    Accepts either USC or location as input.
    
    Note: The WSDL only provides getFdrsStatByUscnos method which takes USC.
    Location-based lookup is not available in the current API.
    
    Args:
        usc: 9-12 digit Unique Service Connection number (optional)
        location: Area/location name (optional) - NOT SUPPORTED by API
    
    Returns:
        Dict with feeder and AE details on success
        None on failure
    
    Response Format (normalized):
    {
        "feeder_name": "Jubilee Hills Feeder",
        "ae_name": "Mr. Rajesh Kumar",
        "ae_contact": "+91-9876543210",
        "office_address": "TGSPDCL Office, Jubilee Hills, Hyderabad",
        "area_covered": "Jubilee Hills, Banjara Hills"
    }
    """
    try:
        # Location-based lookup not supported by API
        if location and not usc:
            print(f"[FEEDER_API] Location-based lookup not supported by API. USC required.")
            return None
        
        # Validate input - USC is required
        if not usc:
            print(f"[FEEDER_API] USC is required for feeder details")
            return None
        
        # Validate USC format (9-12 digits)
        if len(usc) < 9 or len(usc) > 12 or not usc.isdigit():
            print(f"[FEEDER_API] Invalid USC format: {usc}")
            return None
        
        print(f"[FEEDER_API] Calling SOAP getFdrsStatByUscnos for USC: {usc}")
        
        # Create SOAP client with timeout
        # Note: Authentication is passed as parameters, not HTTP Basic Auth
        session = Session()
        transport = Transport(session=session, timeout=API_TIMEOUT)
        
        client = Client(FEEDER_SOAP_URL + "?wsdl", transport=transport)
        
        # Call SOAP method with correct parameters
        # Signature: getFdrsStatByUscnos(uscs: string, username: string, passwd: string)
        # Note: 'uscs' parameter might accept multiple USCs (comma-separated)
        response = client.service.getFdrsStatByUscnos(
            uscs=usc,
            username=FEEDER_USERNAME,
            passwd=FEEDER_PASSWORD
        )
        
        # Parse SOAP response - structure depends on actual API
        if response:
            print(f"[FEEDER_API] Successfully fetched feeder details for USC: {usc}")
            print(f"[FEEDER_API] Raw response: {response}")  # Debug: see actual response
            
            # Response is a JSON string
            try:
                data = json.loads(response)
                print(f"[FEEDER_API] Parsed JSON: {data}")  # Debug: see parsed data
                
                # Check for error
                if data.get("ERROR") == "Y":
                    print(f"[FEEDER_API] API returned error: {data.get('DESC')}")
                    return None
                
                # Parse successful response - actual field names from TGSPDCL API
                # Response format: {"DATA": [{"FEEDER_NAME": "...", "CONTACT_NO": "...", ...}], "ERROR": "N"}
                if data.get("DATA") and len(data.get("DATA", [])) > 0:
                    feeder_info = data["DATA"][0]  # Get first feeder data
                    return {
                        "feeder_name": feeder_info.get('FEEDER_NAME', 'N/A'),
                        "substation_name": feeder_info.get('SUBSTATION_NAME', 'N/A'),
                        "contact_number": feeder_info.get('CONTACT_NO', 'N/A'),
                        "feeder_code": feeder_info.get('FEEDER_CODE', 'N/A')
                    }
                else:
                    print(f"[FEEDER_API] No data in response")
                    return None
            except json.JSONDecodeError:
                print(f"[FEEDER_API] Failed to parse JSON response: {response}")
                return None
        else:
            print(f"[FEEDER_API] Empty response from SOAP API")
            return None
    
    except Exception as e:
        print(f"[FEEDER_API] SOAP error in get_feeder_details: {type(e).__name__}: {e}")
        return None
