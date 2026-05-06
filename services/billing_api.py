#!/usr/bin/env python3
"""
TGSPDCL Billing API Service
============================
Handles all billing-related API calls to TGSPDCL backend.

APIs:
1. getBillHistory - Retrieves billing history for a USC
2. getPresentBill - Retrieves current/present bill for a USC

Architecture:
- Clean separation from business logic
- Proper error handling
- Timeout management
- Returns None on failure (never crashes)
- Logs errors for debugging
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
BILLING_SOAP_URL = os.getenv("BILLING_SOAP_URL")
BILLING_USERNAME = os.getenv("BILLING_USERNAME")
BILLING_PASSWORD = os.getenv("BILLING_PASSWORD")
API_TIMEOUT = 30  # seconds (SOAP can be slower)


def get_bill_history(usc: str) -> Optional[Dict[str, Any]]:
    """
    Fetch billing history for a given USC number using SOAP API.
    
    Args:
        usc: 9-12 digit Unique Service Connection number
    
    Returns:
        Dict with billing history data on success
        None on failure
    
    Response Format (normalized):
    {
        "usc": "123456789012",
        "bills": [
            {
                "month": "January 2026",
                "amount": 1250.00,
                "due_date": "2026-01-15",
                "status": "paid"
            },
            ...
        ]
    }
    """
    try:
        # Validate USC format (9-12 digits)
        if not usc or len(usc) < 9 or len(usc) > 12 or not usc.isdigit():
            print(f"[BILLING_API] Invalid USC format: {usc}")
            return None
        
        print(f"[BILLING_API] Calling SOAP getBillHistory for USC: {usc}")
        
        # Create SOAP client with timeout
        # Note: Authentication is passed as parameters, not HTTP Basic Auth
        session = Session()
        transport = Transport(session=session, timeout=API_TIMEOUT)
        
        client = Client(BILLING_SOAP_URL + "?wsdl", transport=transport)
        
        # Call SOAP method with correct parameters from WSDL
        # Signature: getBillHistory(ukscno: string, username: string, passwd: string)
        response = client.service.getBillHistory(
            ukscno=usc,
            username=BILLING_USERNAME,
            passwd=BILLING_PASSWORD
        )
        
        # Parse SOAP response - response is a JSON string
        if response:
            print(f"[BILLING_API] Successfully fetched bill history for USC: {usc}")
            print(f"[BILLING_API] Raw response: {response}")
            
            try:
                data = json.loads(response)
                
                # Check for error
                if data.get("ERROR") == "Y":
                    print(f"[BILLING_API] API returned error: {data.get('DESC')}")
                    return None
                
                # Parse successful response
                # The billing records are in the DESC field as a JSON string
                bills = []
                
                if data.get("ERROR") == "N":
                    # Success response - DESC contains the billing records as JSON string
                    desc_data = data.get("DESC", "[]")
                    try:
                        billing_records = json.loads(desc_data)
                        
                        # Process each billing record
                        for record in billing_records:
                            try:
                                bills.append({
                                    "month": record.get('MONTH', 'N/A'),
                                    "amount": float(record.get('DEMAND', 0)),
                                    "paid": float(record.get('PAID', 0)),
                                    "arrears": float(record.get('ARREARS', 0)),
                                    "status": record.get('STATUS', 'N/A'),
                                    "units": float(record.get('UNITS', 0))
                                })
                            except (ValueError, TypeError) as e:
                                print(f"[BILLING_API] Error processing record: {e}")
                                continue
                    except json.JSONDecodeError as e:
                        print(f"[BILLING_API] Failed to parse DESC JSON: {e}")
                        return None
                
                return {
                    "usc": usc,
                    "bills": bills
                }
            except json.JSONDecodeError:
                print(f"[BILLING_API] Failed to parse JSON response: {response}")
                return None
        else:
            print(f"[BILLING_API] Empty response from SOAP API")
            return None
    
    except Exception as e:
        print(f"[BILLING_API] SOAP error in get_bill_history: {type(e).__name__}: {e}")
        return None


def get_present_bill(usc: str) -> Optional[Dict[str, Any]]:
    """
    Fetch present/current bill for a given USC number using SOAP API.
    
    Args:
        usc: 9-12 digit Unique Service Connection number
    
    Returns:
        Dict with present bill data on success
        None on failure
    
    Response Format (normalized):
    {
        "usc": "123456789012",
        "bill_month": "February 2026",
        "bill_amount": 1350.00,
        "due_date": "2026-02-15",
        "units_consumed": 250,
        "status": "unpaid"
    }
    """
    try:
        # Validate USC format (9-12 digits)
        if not usc or len(usc) < 9 or len(usc) > 12 or not usc.isdigit():
            print(f"[BILLING_API] Invalid USC format: {usc}")
            return None
        
        print(f"[BILLING_API] Calling SOAP getPresentBill for USC: {usc}")
        
        # Create SOAP client with timeout
        # Note: Authentication is passed as parameters, not HTTP Basic Auth
        session = Session()
        transport = Transport(session=session, timeout=API_TIMEOUT)
        
        client = Client(BILLING_SOAP_URL + "?wsdl", transport=transport)
        
        # Call SOAP method with correct parameters from WSDL
        # Signature: getPresentBill(uscno: string, username: string, passwd: string)
        response = client.service.getPresentBill(
            uscno=usc,
            username=BILLING_USERNAME,
            passwd=BILLING_PASSWORD
        )
        
        # Parse SOAP response - response is a JSON string
        if response:
            print(f"[BILLING_API] Successfully fetched present bill for USC: {usc}")
            
            try:
                data = json.loads(response)
                
                # Check for error
                if data.get("ERROR") == "Y":
                    print(f"[BILLING_API] API returned error: {data.get('DESC')}")
                    return None
                
                # Normalize response to expected format
                # Actual field names from TGSPDCL API:
                # CHARGES = bill amount, BLDUEDT = due date, BLDUNITS = units, BLISUDT = bill date
                return {
                    "usc": usc,
                    "bill_month": data.get('BLISUDT', data.get('bill_month', 'N/A')),
                    "bill_amount": float(data.get('CHARGES', data.get('bill_amount', 0))),
                    "due_date": data.get('BLDUEDT', data.get('due_date', 'N/A')),
                    "units_consumed": int(data.get('BLDUNITS', data.get('units_consumed', 0))),
                    "status": "Paid" if data.get('LAST_PAID_DT') else "Unpaid"
                }
            except json.JSONDecodeError:
                print(f"[BILLING_API] Failed to parse JSON response: {response}")
                return None
        else:
            print(f"[BILLING_API] Empty response from SOAP API")
            return None
    
    except Exception as e:
        print(f"[BILLING_API] SOAP error in get_present_bill: {type(e).__name__}: {e}")
        return None
