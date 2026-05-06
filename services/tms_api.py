#!/usr/bin/env python3
"""
TMS (Ticket Management System) API Service
Handles ticket creation for TGSPDCL complaints
"""

import os
import requests
import json
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

TMS_BASE_URL = os.getenv("TMS_BASE_URL")
TMS_AUTH_ENDPOINT = os.getenv("TMS_AUTH_ENDPOINT")
TMS_CREATE_TICKET_ENDPOINT = os.getenv("TMS_CREATE_TICKET_ENDPOINT")
TMS_AUTH_HEADER = os.getenv("TMS_AUTH_HEADER")

# Cache for auth token
_auth_token = None


def get_tms_auth_token() -> Optional[str]:
    """Get authentication token from TMS API"""
    global _auth_token
    
    try:
        url = f"{TMS_BASE_URL}{TMS_AUTH_ENDPOINT}"
        print(f"[TMS_API] Getting auth token from: {url}")
        
        response = requests.post(
            url,
            json={"action": "GETAUTHORIZATION"},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            token = data.get("TOKENKEY")
            if token:
                _auth_token = token
                print(f"[TMS_API] Auth token obtained successfully")
                return token
        
        print(f"[TMS_API] Auth failed: Status {response.status_code}")
        return None
    
    except Exception as e:
        print(f"[TMS_API] Auth error: {e}")
        return None


def create_ticket(
    consumer_data: Dict[str, Any],
    ae_data: Dict[str, Any],
    phone_number: str,
    complaint_type: str = "power outage"
) -> Optional[str]:
    """
    Create ticket in TMS system
    
    Args:
        consumer_data: RAW data from Consumer API (not normalized)
        ae_data: RAW data from AE API (not normalized)
        phone_number: User's WhatsApp phone number
        complaint_type: Type of complaint
    
    Returns:
        Ticket ID if successful, None otherwise
    """
    try:
        # Get auth token first
        token = get_tms_auth_token()
        if not token:
            print("[TMS_API] Failed to get auth token")
            return None
        
        # Extract required fields from Consumer API (using actual field names from API)
        usc = str(consumer_data.get('ukscno', ''))
        consumer_name = consumer_data.get('consumer_name', 'N/A')
        mobile = str(consumer_data.get('mobileno', phone_number))
        address = consumer_data.get('address', 'N/A')
        area = consumer_data.get('areaname', 'N/A')
        circode = str(consumer_data.get('circode', '21'))  # Default to 21 if not found
        uksec = str(consumer_data.get('uksec', '578'))  # Default to 578 if not found
        section_name = consumer_data.get('secname', 'N/A')
        
        # Extract AE mobile from AE API
        ae_mobile = str(ae_data.get('ae_cell', '')) if ae_data else ''
        
        # Build ticket payload
        payload = {
            "action": "CREATE_TICKET",
            "name": consumer_name,
            "phone": mobile,
            "status": "1",
            "source": 0,
            "priority": "",
            "department": int(circode) if circode else 0,
            "team": int(uksec) if uksec else 0,
            "ticket_owner": "",
            "category": 32,  # Power supply
            "subcategory": 167,  # Total area failure
            "current_ticket_owner": ae_mobile,
            "assigned_by": "AI VOICE BOT",
            "ticket_data": {
                "Name": consumer_name,
                "AE_MOBILE": ae_mobile,
                "Department": circode,
                "Team": uksec,
                "Caller Number": mobile,
                "Circle_readonly": "",
                "Circle": "",
                "Complaint Type": "32",
                "Complaint Sub Type": "167",
                "USC No": usc,
                "Consumer Name": consumer_name,
                "Area": area,
                "Section": section_name,
                "Landmark": "",
                "Additional Info": "",
                "SC NO": uksec,
                "Address": address,
                "Remarks": ""
            }
        }
        
        # Create ticket
        url = f"{TMS_BASE_URL}{TMS_CREATE_TICKET_ENDPOINT}"
        print(f"[TMS_API] Creating ticket at: {url}")
        
        # Use the token directly in Authorization header (as shown in Postman collection)
        headers = {
            "Authorization": token,
            "Content-Type": "application/json"
        }
        
        print(f"[TMS_API] Payload: {json.dumps(payload, indent=2)}")
        print(f"[TMS_API] Auth Token: {token[:20]}...")
        
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=15
        )
        
        print(f"[TMS_API] Response Status: {response.status_code}")
        print(f"[TMS_API] Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            status = data.get("STATUS", "")
            
            # Check for success or duplicate ticket
            if status in ["TMSS001", "TKTER101"]:
                ticket_id = data.get("ticket_number") or data.get("ticket_id") or data.get("TICKET_ID") or data.get("id")
                
                if ticket_id:
                    if status == "TKTER101":
                        print(f"[TMS_API] Ticket already exists: {ticket_id}")
                    else:
                        print(f"[TMS_API] Ticket created successfully: {ticket_id}")
                    return str(ticket_id)
        
        print(f"[TMS_API] Ticket creation failed")
        return None
    
    except Exception as e:
        print(f"[TMS_API] Exception: {e}")
        import traceback
        traceback.print_exc()
        return None
