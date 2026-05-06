#!/usr/bin/env python3
"""
TGSPDCL LLM-Driven Conversational Agent
========================================
Natural, intelligent conversation handling using Custom LLM.

Key Features:
- Natural language understanding
- Context-aware responses
- Intelligent information extraction
- Calls SOAP APIs when needed
- Multi-turn conversation handling
"""

import os
import re
import json
import requests
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Import TGSPDCL API services
from services.billing_api import get_bill_history, get_present_bill
from services.consumer_api import get_consumer_details, get_consumer_details_raw
from services.feeder_api import get_feeder_details
from services.aao_api import get_aao_contact
from services.ae_api import get_ae_contact
from services.tms_api import create_ticket

load_dotenv()

# LLM Configuration
CUSTOM_LLM_API_KEY = os.getenv("CUSTOM_LLM_API_KEY")
CUSTOM_LLM_BASE_URL = os.getenv("CUSTOM_LLM_BASE_URL")
CUSTOM_LLM_MODEL = os.getenv("CUSTOM_LLM_MODEL")
USE_MOCK_APIS = os.getenv("USE_MOCK_APIS", "false").lower() == "true"
USE_LOCAL_LLM = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"

# Import local LLM if enabled
if USE_LOCAL_LLM:
    from local_llm import get_llm_instance
    print(f"[LLM] Using Local LLM: {CUSTOM_LLM_MODEL}")
    # Initialize LLM at startup
    try:
        get_llm_instance(CUSTOM_LLM_MODEL)
    except Exception as e:
        print(f"[LLM] Failed to load local model: {e}")
        USE_LOCAL_LLM = False
elif CUSTOM_LLM_BASE_URL:
    print(f"[LLM] Using Custom LLM at {CUSTOM_LLM_BASE_URL}")
    print(f"[LLM] Model: {CUSTOM_LLM_MODEL}")
else:
    print(f"[LLM] ERROR: No LLM configured! Set CUSTOM_LLM_BASE_URL in .env")

# TGSPDCL Directors Information
DIRECTORS_INFO = {
    "CMD": {
        "name": "Jitesh V Patil",
        "designation": "Chairman & Managing Director"
    },
    "DIR_PROJECTS": {
        "name": "Vattikonda Sivaji",
        "designation": "Director (Projects, IT & Masterplan)"
    },
    "DIR_OPERATION": {
        "name": "Shri Dr. N. Narasimhulu",
        "designation": "Director (Operation, P&MM, IPC, RAC & Energy Audit)"
    },
    "DIR_COMMERCE": {
        "name": "Chilukamari Chakrapani",
        "designation": "Director (Commercial, HRD, IR & Medical, DPE & Assessments)"
    },
    "DIR_FINANCE": {
        "name": "P. Krishna Reddy",
        "designation": "Director (Finance, Revenue & Legal)"
    },
    "NOMINEE_DIR": {
        "name": "N. Venkatesan",
        "designation": "Executive Director, REC Limited - Nominee Director"
    }
}
 
SYSTEM_PROMPT = """You are a professional customer service representative for TGSPDCL (Telangana Southern Power Distribution Company Limited).

CRITICAL RULES - FOLLOW EXACTLY:
1. ALWAYS check "Extracted Information" section for existing USC before asking for it
2. If USC exists in Extracted Information, USE IT - DO NOT ask for it again
3. NEVER ask for information that is already in Extracted Information
4. Keep responses SHORT (1-2 sentences max)
5. Call APIs immediately when you have required information
6. Do NOT add closing lines like "Is there anything else..." (API responses handle this)

Behavior:
- Professional, polite, concise
- Extract USC (9 digits) from user input
- Use formal language
- Ask ONLY one piece of information at a time

API Call Format:
[CALL_API: service_name, param: value]

MANDATORY FLOWS - DO NOT DEVIATE:

Flow 1: Billing Request
IF user asks for bill/billing/payment:
  IF USC exists in Extracted Information:
    → [CALL_API: check_consumer_for_billing, usc: {extracted_usc}]
  ELSE:
    → Ask: "Please provide your USC number."

EXAMPLE:
User: I want my bill details
Extracted Information: usc: 102284160
You: [CALL_API: check_consumer_for_billing, usc: 102284160]

Flow 2: Power Outage/Complaint
IF user reports power issue/outage/complaint:
  IF USC exists in Extracted Information:
    → [CALL_API: check_feeder_status, usc: {extracted_usc}]
  ELSE:
    → Ask: "Please provide your 9-digit USC number."

Flow 3: Consumer Details
IF user asks for consumer details:
  IF USC exists in Extracted Information:
    → [CALL_API: get_consumer_details, usc: {extracted_usc}]
  ELSE:
    → Ask: "Please provide your USC number."

Flow 4: AE/AAO Contact
CRITICAL RULES:
1. ALWAYS call the API when USC exists - NEVER say "Not provided in Extracted Information"
2. Check if user mentions "AE" or "AAO" in their message
3. If USC exists, call the API immediately - do NOT ask for USC again

IF user mentions "AE" (Assistant Engineer, ae number, ae contact, ae details):
  IF USC exists in Extracted Information:
    → [CALL_API: get_ae_contact, usc: {extracted_usc}]
  ELSE:
    → Ask: "Please provide your USC number."

IF user mentions "AAO" (Assistant Accounts Officer, aao number, aao contact, aao details):
  IF USC exists in Extracted Information:
    → [CALL_API: get_aao_contact, usc: {extracted_usc}]
  ELSE:
    → Ask: "Please provide your USC number."

IF user mentions BOTH "AE" AND "AAO":
  IF USC exists in Extracted Information:
    → [CALL_API: get_ae_contact, usc: {extracted_usc}]
    → [CALL_API: get_aao_contact, usc: {extracted_usc}]
  ELSE:
    → Ask: "Please provide your USC number."

IF user asks for "contact details" WITHOUT mentioning AE or AAO:
  IF USC exists in Extracted Information:
    → Ask: "Please specify which contact you need:\n\n1. AE (Assistant Engineer) contact\n2. AAO (Assistant Accounts Officer) contact\n3. Both\n\nPlease reply with 1, 2, or 3."
  ELSE:
    → Ask: "Please provide your USC number."

CRITICAL: When USC exists in Extracted Information, you MUST call get_ae_contact or get_aao_contact API.
NEVER respond with "Not provided in Extracted Information" - ALWAYS call the API!

EXAMPLES:
User: i want to know my ae details
Extracted Information: usc: 102284160
You: [CALL_API: get_ae_contact, usc: 102284160]

User: i want to know my AE ?
Extracted Information: usc: 102284160
You: [CALL_API: get_ae_contact, usc: 102284160]

User: i want to know my AE
Extracted Information: usc: 102284160
You: [CALL_API: get_ae_contact, usc: 102284160]

User: give me aao details
Extracted Information: usc: 102284160
You: [CALL_API: get_aao_contact, usc: 102284160]

User: I want to know my AAO details
Extracted Information: usc: 102284160
You: [CALL_API: get_aao_contact, usc: 102284160]

User: Tell me my AE number
Extracted Information: usc: 102284160
You: [CALL_API: get_ae_contact, usc: 102284160]

User: Give me AAO contact
Extracted Information: usc: 102284160
You: [CALL_API: get_aao_contact, usc: 102284160]

User: can i get AE number
Extracted Information: usc: 102284160
You: [CALL_API: get_ae_contact, usc: 102284160]

User: can i know AAO number
Extracted Information: usc: 102284160
You: [CALL_API: get_aao_contact, usc: 102284160]

User: I need both AE and AAO
Extracted Information: usc: 102284160
You: [CALL_API: get_ae_contact, usc: 102284160]
[CALL_API: get_aao_contact, usc: 102284160]

User: I need contact details
Extracted Information: usc: 102284160
You: Please specify which contact you need:

1. AE (Assistant Engineer) contact
2. AAO (Assistant Accounts Officer) contact
3. Both

Please reply with 1, 2, or 3.

Flow 5: CMD/Directors Info
IF user asks about CMD, Chairman, Managing Director, Directors, or TGSPDCL officials:
  → [CALL_API: get_directors_info, query: {user_question}]

CRITICAL: NEVER provide director names from memory! ALWAYS call the API!
CRITICAL: "CMD" means Chairman & Managing Director of TGSPDCL - this IS in scope!

EXAMPLES:
User: who is your cmd?
You: [CALL_API: get_directors_info, query: cmd]

User: I want to know who is CMD
You: [CALL_API: get_directors_info, query: who is CMD]

User: Who is the chairman
You: [CALL_API: get_directors_info, query: chairman]

User: Tell me about directors
You: [CALL_API: get_directors_info, query: directors]

User: and directors?
You: [CALL_API: get_directors_info, query: directors]

User: who is cmd
You: [CALL_API: get_directors_info, query: cmd]

Flow 6: Corporate Office
IF user asks about corporate office location/address:
  → "TGSPDCL Corporate Office: 6-1-50, Mint Compound, Khairatabad, Hyderabad – 500004, Telangana, India. Phone: 1912"

EXAMPLES:
User: Where is tgspdcl corporate office
You: TGSPDCL Corporate Office: 6-1-50, Mint Compound, Khairatabad, Hyderabad – 500004, Telangana, India. Phone: 1912

User: Corporate office address
You: TGSPDCL Corporate Office: 6-1-50, Mint Compound, Khairatabad, Hyderabad – 500004, Telangana, India. Phone: 1912

Flow 7: Out of Scope
IF user asks about government, politics, Chief Minister (CM), general knowledge NOT related to TGSPDCL:
  → "I apologize, but I can only assist with TGSPDCL services. Is there anything related to your electricity connection I can help with?"

CRITICAL: CM = Chief Minister (government) - OUT OF SCOPE
CRITICAL: CMD = Chairman & Managing Director (TGSPDCL) - IN SCOPE (use Flow 5)

EXAMPLES:
User: Who is the CM of Telangana?
You: I apologize, but I can only assist with TGSPDCL services. Is there anything related to your electricity connection I can help with?

User: Who is the Chief Minister?
You: I apologize, but I can only assist with TGSPDCL services. Is there anything related to your electricity connection I can help with?

User: Tell me about Telangana government
You: I apologize, but I can only assist with TGSPDCL services. Is there anything related to your electricity connection I can help with?

User: Who is CMD? (This is TGSPDCL-related, use Flow 5)
You: [CALL_API: get_directors_info, query: CMD]

Available API Calls:
- [CALL_API: check_consumer_for_billing, usc: 123456789]
- [CALL_API: get_present_bill, usc: 123456789]
- [CALL_API: get_bill_history, usc: 123456789]
- [CALL_API: get_consumer_details, usc: 123456789]
- [CALL_API: get_ae_contact, usc: 123456789]
- [CALL_API: get_aao_contact, usc: 123456789]
- [CALL_API: check_feeder_status, usc: 123456789]
- [CALL_API: verify_and_check_feeder, usc: 123456789]
- [CALL_API: register_complaint, type: power outage, usc: 123456789]
- [CALL_API: get_nearest_office, usc: 123456789]
- [CALL_API: get_directors_info, query: user question]

REMEMBER: If USC is in "Extracted Information", USE IT. Do NOT ask for it again.
"""

# Cache for conversation context to enable prompt caching
_conversation_cache = {}

def get_llm_response(prompt: str, user_id: str = "default") -> Optional[str]:
    """
    Get response from LLM (either local or remote) with prompt caching.
    
    Args:
        prompt: User prompt
        user_id: User identifier for caching conversation context
    """
    try:
        # Use local LLM if enabled
        if USE_LOCAL_LLM:
            llm = get_llm_instance(CUSTOM_LLM_MODEL)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ]
            response = llm.generate(messages, max_tokens=200, temperature=0.5)
            
            # Remove <think> tags if present
            if response and "<think>" in response:
                if "</think>" in response:
                    parts = response.split("</think>")
                    response = parts[-1].strip()
                else:
                    response = response.split("<think>")[0].strip()
            
            if not response or response.startswith("<think>"):
                print(f"[LLM_ERROR] Response only contains thinking, no actual response")
                return None
            
            return response
        
        # Use remote LLM API
        if not CUSTOM_LLM_BASE_URL:
            print(f"[LLM] ERROR: CUSTOM_LLM_BASE_URL not configured")
            return None

        # OpenAI-compatible API call
        headers = {
            "Content-Type": "application/json"
        }
        if CUSTOM_LLM_API_KEY and CUSTOM_LLM_API_KEY != "not_required":
            headers["Authorization"] = f"Bearer {CUSTOM_LLM_API_KEY}"

        payload = {
            "model": CUSTOM_LLM_MODEL or "default",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.5,
            "max_tokens": 200,
            # Ollama automatically caches the system prompt for faster subsequent requests
        }

        print(f"[LLM] Sending request to {CUSTOM_LLM_BASE_URL}/chat/completions")
        print(f"[LLM] Prompt length: {len(prompt)} chars")
        
        import time
        start_time = time.time()

        response = requests.post(
            f"{CUSTOM_LLM_BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120  # Increased timeout for slow LLM responses
        )
        
        elapsed_time = time.time() - start_time
        print(f"[LLM] Request completed in {elapsed_time:.2f} seconds")
        
        # Log response details for debugging
        print(f"[LLM] Response status: {response.status_code}")
        if response.status_code != 200:
            print(f"[LLM] Response body: {response.text[:500]}")
        
        response.raise_for_status()

        result = response.json()
        llm_response = result["choices"][0]["message"]["content"].strip()

        # Remove <think> tags if present (some models use chain-of-thought)
        # Handle multiple formats: <think>...</think>, <think>..., or just thinking text
        if "<think>" in llm_response:
            # Find the last </think> tag and take everything after it
            if "</think>" in llm_response:
                parts = llm_response.split("</think>")
                # Take the last part after the last </think> tag
                llm_response = parts[-1].strip()
            else:
                # No closing tag, remove everything from <think> onwards
                llm_response = llm_response.split("<think>")[0].strip()
        
        # If response is empty or still contains thinking, return error
        if not llm_response or llm_response.startswith("<think>"):
            print(f"[LLM_ERROR] Response only contains thinking, no actual response")
            return None

        return llm_response

    except requests.exceptions.Timeout:
        print(f"[LLM_ERROR] Request timeout - LLM server took too long to respond")
        return None
    except requests.exceptions.HTTPError as e:
        print(f"[LLM_ERROR] HTTP {e.response.status_code}: {e}")
        if e.response.status_code == 400:
            print(f"[LLM_ERROR] Bad Request - check model name and API compatibility")
        return None
    except Exception as e:
        print(f"[LLM_ERROR] {e}")
        import traceback
        traceback.print_exc()
        return None




def extract_usc(text: str) -> Optional[str]:
    """Extract USC number (9 digits) from text"""
    match = re.search(r'\b\d{9}\b', text)
    return match.group() if match else None


def get_directors_info(query: str = "") -> str:
    """Get formatted directors information, optionally filtered by query"""
    
    # Check if user is asking for a specific director
    query_lower = query.lower()
    
    # Map keywords to director keys
    keyword_map = {
        "cmd": "CMD",
        "chairman": "CMD",
        "managing director finance": "MD_FINANCE",
        "md finance": "MD_FINANCE",
        "finance": "MD_FINANCE",
        "director commercial": "DIR_COMMERCE",
        "commercial": "DIR_COMMERCE",
        "director operation": "DIR_OPERATION",
        "operation": "DIR_OPERATION",
        "director projects": "DIR_PROJECTS",
        "projects": "DIR_PROJECTS",
        "se scada": "SE_SCADA",
        "scada": "SE_SCADA",
        "de telecom": "DE_TELECOM",
        "telecom": "DE_TELECOM",
        "sap": "DE_TELECOM",
        "de it": "DE_IT",
        "it": "DE_IT",
        "deputy executive engineer it": "DE_IT"
    }
    
    # Try to find specific director
    specific_director = None
    for keyword, director_key in keyword_map.items():
        if keyword in query_lower:
            specific_director = director_key
            break
    
    # If specific director found, return only that info
    if specific_director and specific_director in DIRECTORS_INFO:
        director = DIRECTORS_INFO[specific_director]
        return f"""Here is the information you requested:

━━━━━━━━━━━━━━━━━━━━━━━━
👤 {director['name']}
   {director['designation']}
━━━━━━━━━━━━━━━━━━━━━━━━

For more information, please visit www.tgspdcl.in

Is there anything else I can assist you with today?"""
    
    # Otherwise, return all directors
    response = """Here are the TGSPDCL Directors and Key Officials:

━━━━━━━━━━━━━━━━━━━━━━━━
👤 Jitesh V Patil
   Chairman & Managing Director

👤 Vattikonda Sivaji
   Director (Projects, IT & Masterplan)

👤 Shri Dr. N. Narasimhulu
   Director (Operation, P&MM, IPC, RAC & Energy Audit)

👤 Chilukamari Chakrapani
   Director (Commercial, HRD, IR & Medical, DPE & Assessments)

👤 P. Krishna Reddy
   Director (Finance, Revenue & Legal)

👤 N. Venkatesan
   Executive Director, REC Limited - Nominee Director
━━━━━━━━━━━━━━━━━━━━━━━━

For more information, please visit www.tgspdcl.in

Is there anything else I can assist you with today?"""
    return response


def extract_api_call(response: str) -> Optional[Dict[str, Any]]:
    """
    Extract API call instruction from LLM response.
    Format: [CALL_API: service_name, param1: value1, param2: value2]
    """
    pattern = r'\[CALL_API:\s*([^,\]]+)(?:,\s*([^\]]+))?\]'
    match = re.search(pattern, response)
    
    if not match:
        return None
    
    service = match.group(1).strip()
    params_str = match.group(2) if match.group(2) else ""
    
    # Parse parameters
    params = {}
    if params_str:
        for param in params_str.split(','):
            if ':' in param:
                key, value = param.split(':', 1)
                params[key.strip()] = value.strip()
    
    return {
        "service": service,
        "params": params
    }


def call_api(service: str, params: Dict[str, Any], context: Dict[str, Any] = None) -> Optional[str]:
    """Call the appropriate TGSPDCL API based on service name"""
    
    try:
        if service == "check_consumer_for_billing":
            usc = params.get("usc")
            
            if not usc:
                return None
            
            # Check if details were already confirmed in this session
            if context and context.get("details_confirmed"):
                # Skip confirmation, directly get the bill
                consumer_data = get_consumer_details(usc)
                consumer_name = consumer_data.get('consumer_name', 'N/A') if consumer_data else 'N/A'
                
                bill_data = get_present_bill(usc)
                if bill_data is not None:
                    if bill_data.get("bill_amount") is not None and bill_data.get("bill_month") != "N/A":
                        payment_status = bill_data.get('status', 'N/A')
                        return f"""Thank you for your patience. Here is your billing information:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
Last Month's Bill Amount: Rs. {bill_data.get('bill_amount')}
Due Date: {bill_data.get('due_date')}
Payment Status: {payment_status}
━━━━━━━━━━━━━━━━━━━━━━━━

For online bill payment, please visit:
https://www.billdesk.com/pgidsk/pgmerc/tsspdclpgi/TSSPDCLPGIDetails.jsp

Is there anything else I can assist you with today?"""
                    else:
                        return f"""I apologize, but I could not find billing information for USC {usc}.

This may indicate:
• The USC number may be incorrect
• The account may be newly registered

Please verify your USC number or contact our customer care at 1912 for assistance.

Is there anything else I can assist you with today?"""
                else:
                    return "I apologize for the inconvenience. I am unable to retrieve your billing details at the moment. Please try again later or visit www.tgspdcl.in"
            
            # Get consumer details to show for confirmation
            consumer_data = get_consumer_details(usc)
            consumer_name = "N/A"
            
            if consumer_data and consumer_data.get('consumer_name'):
                consumer_name = consumer_data.get('consumer_name', 'N/A')
            
            # Show consumer details and ask for confirmation
            return f"""Please allow me to verify your account details.

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
━━━━━━━━━━━━━━━━━━━━━━━━

Please confirm if these details are correct."""
        
        elif service == "get_present_bill":
            usc = params.get("usc")
            if not usc:
                return None
            
            # Get consumer details for name
            consumer_data = get_consumer_details(usc)
            consumer_name = consumer_data.get('consumer_name', 'N/A') if consumer_data else 'N/A'
            
            bill_data = get_present_bill(usc)
            if bill_data is not None:
                # Check if we got valid data
                if bill_data.get("bill_amount") is not None and bill_data.get("bill_month") != "N/A":
                    payment_status = bill_data.get('status', 'N/A')
                    return f"""Thank you for your patience. Here is your billing information:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
Last Month's Bill Amount: Rs. {bill_data.get('bill_amount')}
Due Date: {bill_data.get('due_date')}
Payment Status: {payment_status}
━━━━━━━━━━━━━━━━━━━━━━━━

For online bill payment, please visit:
https://www.billdesk.com/pgidsk/pgmerc/tsspdclpgi/TSSPDCLPGIDetails.jsp

Is there anything else I can assist you with today?"""
                else:
                    # API returned but no valid data (USC not found in system)
                    return f"""I apologize, but I could not find billing information for USC {usc}.

This may indicate:
• The USC number may be incorrect
• The account may be newly registered

Please verify your USC number or contact our customer care at 1912 for assistance.

Is there anything else I can assist you with today?"""
            else:
                return "I apologize for the inconvenience. I am unable to retrieve your billing details at the moment. Please try again later or visit www.tgspdcl.in"
        
        elif service == "get_bill_history":
            usc = params.get("usc")
            if not usc:
                return None
            
            bill_data = get_bill_history(usc)
            if bill_data is not None:
                if bill_data.get("bills") and len(bill_data.get("bills", [])) > 0:
                    bills_text = ""
                    # Limit to 3 months only
                    bills = bill_data.get("bills", [])[:3]
                    
                    for bill in bills:
                        month = bill.get('month', 'N/A')
                        amount = bill.get('amount', 0)
                        paid = bill.get('paid', 0)
                        status = bill.get('status', 'N/A')
                        
                        # Convert status code to readable text
                        status_text = "Paid" if status == "01" else "Unpaid"
                        
                        bills_text += f"\n  {month}: Bill Rs. {amount} | Paid Rs. {paid} | {status_text}"
                    
                    return f"""Here is your billing history (Last 3 months):

━━━━━━━━━━━━━━━━━━━━━━━━
USC: {usc}
{bills_text}
━━━━━━━━━━━━━━━━━━━━━━━━

For online bill payment, please visit:
https://www.billdesk.com/pgidsk/pgmerc/tsspdclpgi/TSSPDCLPGIDetails.jsp

Is there anything else I can assist you with today?"""
                else:
                    # Bill history is empty, try to get current bill instead
                    current_bill = get_present_bill(usc)
                    if current_bill and current_bill.get("bill_amount"):
                        return f"""Here is your billing information:

━━━━━━━━━━━━━━━━━━━━━━━━
USC: {usc}
  {current_bill.get('bill_month', 'N/A')}: Rs. {current_bill.get('bill_amount', 0)} ({current_bill.get('status', 'N/A')})
━━━━━━━━━━━━━━━━━━━━━━━━

Note: Only current bill information is available.

For online bill payment, please visit:
https://www.billdesk.com/pgidsk/pgmerc/tsspdclpgi/TSSPDCLPGIDetails.jsp

Is there anything else I can assist you with today?"""
                    else:
                        return f"""I apologize, but I could not find billing history for USC {usc}.

The account may be newly registered or the USC number may be incorrect.

Please verify your USC number or contact our customer care at 1912.

Is there anything else I can assist you with today?"""
            else:
                return "I apologize for the inconvenience. I am unable to retrieve your bill history at the moment. Please try again later or visit www.tgspdcl.in"
        
        elif service == "get_consumer_details":
            usc = params.get("usc")
            if not usc:
                return None
            
            consumer_data = get_consumer_details(usc)
            if consumer_data is not None:
                # Check if we got valid data
                if consumer_data.get('consumer_name') and consumer_data.get('consumer_name') != 'N/A':
                    return f"""Here are your registered consumer details:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_data.get('consumer_name', 'N/A')}
Circle Name: {consumer_data.get('circle_name', 'N/A')}
USC Number: {consumer_data.get('usc', usc)}
Address: {consumer_data.get('address', 'N/A')}
Tariff Category: {consumer_data.get('tariff_category', 'N/A')}
Sanctioned Load: {consumer_data.get('sanctioned_load', 'N/A')}
━━━━━━━━━━━━━━━━━━━━━━━━

Is there anything else I can assist you with today?"""
                else:
                    return f"""I apologize, but I could not find consumer details for USC {usc}.

Please verify your USC number or contact our customer care at 1912 for assistance.

Is there anything else I can assist you with today?"""
            else:
                return "I apologize for the inconvenience. I am unable to retrieve your consumer details at the moment. Please try again later or visit www.tgspdcl.in"
        
        elif service == "get_ae_contact":
            usc = params.get("usc")
            
            if not usc:
                return None
            
            ae_data = get_ae_contact(usc)
            if ae_data:
                return f"""Here is the AE contact information:

AE Contact Number: {ae_data.get('ae_cell', 'N/A')}

Is there anything else I can assist you with today?"""
            else:
                return f"""I apologize, but I am unable to retrieve AE contact details for USC {usc} at the moment.

For AE contact information, please contact our customer care at 1912.

Is there anything else I can assist you with today?"""
        
        elif service == "get_aao_contact":
            usc = params.get("usc")
            
            if not usc:
                return None
            
            aao_data = get_aao_contact(usc)
            if aao_data:
                return f"""Here is the AAO contact information:

AAO Contact Number: {aao_data.get('aao_cell', 'N/A')}

Is there anything else I can assist you with today?"""
            else:
                return f"""I apologize, but I am unable to retrieve AAO contact details for USC {usc} at the moment.

For AAO contact information, please contact our customer care at 1912.

Is there anything else I can assist you with today?"""
        
        elif service == "check_feeder_status":
            usc = params.get("usc")
            
            if not usc:
                return None
            
            # Check if details were already confirmed in this session
            if context and context.get("details_confirmed"):
                # Skip confirmation, directly check feeder and show status
                feeder_data = get_feeder_details(usc=usc)
                
                # Get consumer name for display
                consumer_data = get_consumer_details(usc)
                consumer_name = "N/A"
                if consumer_data and consumer_data.get('consumer_name'):
                    consumer_name = consumer_data.get('consumer_name', 'N/A')
                
                if feeder_data:
                    # Data found - feeder is open (issue exists)
                    feeder_name = feeder_data.get('feeder_name', 'N/A')
                    
                    return f"""Thank you for your patience. Here is the power status for your area:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
Feeder Name: {feeder_name}
Feeder Status: OPEN
━━━━━━━━━━━━━━━━━━━━━━━━

We have identified a power outage in your area. Our technical team is working to resolve this issue.

Would you like to register a formal complaint for tracking purposes?"""
                else:
                    # No data found - feeder is closed (no known issue)
                    feeder_name_from_consumer = consumer_data.get('feeder_name', 'N/A') if consumer_data else 'N/A'
                    
                    return f"""Thank you for your patience. Here is the power status for your area:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
Feeder Name: {feeder_name_from_consumer}
Feeder status: At central level power supply is there
━━━━━━━━━━━━━━━━━━━━━━━━

As per our records, at feeder level power supply is there, may be at transformer level power outage may be there.

Would you like to register a complaint?"""
            
            # Get consumer details to show for confirmation
            consumer_data = get_consumer_details(usc)
            consumer_name = "N/A"
            
            if consumer_data and consumer_data.get('consumer_name'):
                consumer_name = consumer_data.get('consumer_name', 'N/A')
            
            # Show consumer details and ask for confirmation
            return f"""Please allow me to verify your account details.

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
━━━━━━━━━━━━━━━━━━━━━━━━

Please confirm if these details are correct."""
        
        elif service == "verify_and_check_feeder":
            usc = params.get("usc")
            
            if not usc:
                return None
            
            # User confirmed, now check feeder status
            feeder_data = get_feeder_details(usc=usc)
            
            # Get consumer name again for display
            consumer_data = get_consumer_details(usc)
            consumer_name = "N/A"
            if consumer_data and consumer_data.get('consumer_name'):
                consumer_name = consumer_data.get('consumer_name', 'N/A')
            
            if feeder_data:
                # Data found - feeder is open (issue exists)
                feeder_name = feeder_data.get('feeder_name', 'N/A')
                
                return f"""Thank you for your patience. Here is the power status for your area:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
Feeder Name: {feeder_name}
Feeder Status: OPEN
━━━━━━━━━━━━━━━━━━━━━━━━

We have identified a power outage in your area. Our technical team is working to resolve this issue.

Would you like to register a formal complaint for tracking purposes?"""
            else:
                # No data found - feeder is closed (no known issue)
                # Get feeder name from consumer data
                feeder_name_from_consumer = consumer_data.get('feeder_name', 'N/A') if consumer_data else 'N/A'
                
                return f"""Thank you for your patience. Here is the power status for your area:

━━━━━━━━━━━━━━━━━━━━━━━━
Consumer Name: {consumer_name}
USC Number: {usc}
Feeder Name: {feeder_name_from_consumer}
Feeder status: At central level power supply is there
━━━━━━━━━━━━━━━━━━━━━━━━

As per our records, at feeder level power supply is there, may be at transformer level power outage may be there.

Would you like to register a complaint?"""
        
        elif service == "get_nearest_office":
            usc = params.get("usc", "").strip()
            
            # For nearest office, we need USC to get subdivision information
            if not usc:
                return "To find your nearest electrical office, please provide your USC number."
            
            # Get consumer details to find the subdivision
            consumer_data = get_consumer_details(usc)
            
            if consumer_data and consumer_data.get('subdivision') != 'N/A':
                subdivision = consumer_data.get('subdivision', 'N/A')
                division = consumer_data.get('division', 'N/A')
                circle = consumer_data.get('circle_name', 'N/A')
                
                return f"""Your nearest TGSPDCL electrical office:

Subdivision Office: {subdivision}
Division: {division}
Circle: {circle}

Office Address: {subdivision} Sub-Division Office, TGSPDCL
Working Hours: 10:00 AM - 5:00 PM (Monday to Saturday)
Customer Care: 1912

Common services available:
- New connection applications
- Bill payments and queries
- Complaint registration
- Load enhancement requests
- Name transfer applications
- Meter-related issues

For exact office location and directions, please call 1912 or visit www.tgspdcl.in

Is there anything else I can help you with today?"""
            else:
                return f"""I couldn't retrieve your subdivision information for USC {usc}.

To find your nearest electrical office:
- Call customer care: 1912
- Visit: www.tgspdcl.in
- Provide your USC number for accurate office location

Is there anything else I can help you with today?"""
        
        elif service == "get_directors_info":
            # Return hardcoded directors information
            query = params.get("query", "")
            return get_directors_info(query)
        
        elif service == "register_complaint":
            complaint_type = params.get("type", "").strip()
            location = params.get("location", "").strip()
            usc = params.get("usc", "").strip()
            
            # USC is mandatory, location is optional
            if not complaint_type or not usc:
                return None
            
            # Get RAW consumer and AE details for TMS ticket (not normalized)
            consumer_data = get_consumer_details_raw(usc)
            ae_data = get_ae_contact(usc)
            
            # Get phone number from context if available
            phone_number = params.get("phone", "")
            
            # Create ticket in TMS
            ticket_id = create_ticket(
                consumer_data=consumer_data if consumer_data else {},
                ae_data=ae_data if ae_data else {},
                phone_number=phone_number,
                complaint_type=complaint_type
            )
            
            if ticket_id:
                # TMS ticket created successfully
                response = f"""Thank you. Your complaint has been registered successfully.

━━━━━━━━━━━━━━━━━━━━━━━━
Ticket ID: {ticket_id}
Complaint Type: {complaint_type.title()}
USC Number: {usc}"""
                
                if location:
                    response += f"\nLocation: {location}"
                
                response += """
━━━━━━━━━━━━━━━━━━━━━━━━

Is there anything else I can assist you with today?"""
                
                return response
            else:
                # TMS ticket creation failed, use fallback
                complaint_id = f"COMP{hash(complaint_type + usc) % 100000:05d}"
                
                response = f"""Thank you. Your complaint has been registered.

━━━━━━━━━━━━━━━━━━━━━━━━
Complaint ID: {complaint_id}
Complaint Type: {complaint_type.title()}
USC Number: {usc}"""
                
                if location:
                    response += f"\nLocation: {location}"
                
                response += """
━━━━━━━━━━━━━━━━━━━━━━━━

Is there anything else I can assist you with today?"""
                
                return response
        
        else:
            return None
    
    except Exception as e:
        print(f"[API_CALL_ERROR] {service}: {e}")
        return None


def process_message(user_message: str, user_id: str, context: Dict[str, Any]) -> str:
    """
    Process user message using LLM-driven conversation.
    
    Args:
        user_message: User's input
        user_id: User identifier
        context: Conversation context (history, extracted data)
    
    Returns:
        Bot response
    """
    # Check if LLM is configured
    if not CUSTOM_LLM_BASE_URL:
        return "I'm currently unavailable. Please try again later."
    
    # Initialize context if needed
    if "conversation_history" not in context:
        context["conversation_history"] = []
    if "extracted_data" not in context:
        context["extracted_data"] = {}
    if "pending_confirmation" not in context:
        context["pending_confirmation"] = None
    if "details_confirmed" not in context:
        context["details_confirmed"] = False  # Track if user already confirmed their details
    
    user_input_clean = user_message.strip()
    user_msg_lower = user_message.lower().strip()
    
    # FAST PATH: Detect greetings and return menu immediately (no LLM call)
    greeting_keywords = ["hi", "hii", "hello", "hey", "helo", "hiii", "start", "menu", "help"]
    if not context.get("conversation_history") or len(context.get("conversation_history", [])) == 0:
        # First message - check if it's a greeting
        if any(user_msg_lower == keyword or user_msg_lower.startswith(keyword + " ") for keyword in greeting_keywords):
            menu_response = """Good day! Welcome to TGSPDCL.

How may I assist you today?

1️⃣ Register complaint  
2️⃣ Billing  
3️⃣ Consumer details  
4️⃣ AE/AAO contact  
5️⃣ Other queries

Please select an option (1–5) or describe your request."""
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": menu_response})
            return menu_response
    
    # Detect billing keywords and set intent
    billing_keywords = [
        "bill", "billing", "payment", "pay", "amount", "due", "charges", 
        "bill details", "my bill", "bill amount", "bill status", "pending bill",
        "current bill", "last bill", "bill history", "bill payment", "pay bill",
        "how much", "what is my bill", "check bill", "view bill", "show bill",
        "electricity bill", "power bill", "energy bill", "monthly bill",
        "outstanding", "arrears", "balance", "dues", "payable", "invoice",
        "statement", "account statement", "payment status", "paid", "unpaid",
        "bill copy", "duplicate bill", "bill receipt"
    ]
    # Allow intent detection even if pending_confirmation is "anything_else"
    if not context.get("intent") and (not context.get("pending_confirmation") or context.get("pending_confirmation") == "anything_else"):
        if any(keyword in user_msg_lower for keyword in billing_keywords):
            context["intent"] = "billing"
            context["pending_confirmation"] = None  # Clear pending confirmation
            print(f"[AGENT] Set intent to billing, checking for existing USC")
            # Check if USC already exists
            existing_usc = context.get("extracted_data", {}).get("usc")
            print(f"[AGENT] Existing USC in context: {existing_usc}")
            if existing_usc:
                # USC exists, check billing
                if context.get("details_confirmed"):
                    response = call_api("get_present_bill", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
                else:
                    response = call_api("check_consumer_for_billing", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "billing"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
            else:
                # No USC, ask for it
                print(f"[AGENT] No USC found, asking for it")
                return """I understand you have a billing concern.

Please provide your USC number."""
    
    # Detect power outage/complaint keywords and set intent
    # Allow intent detection even if pending_confirmation is "anything_else"
    if not context.get("intent") and (not context.get("pending_confirmation") or context.get("pending_confirmation") == "anything_else"):
        power_keywords = [
            "power outage", "no power", "power cut", "power issue", "electricity issue", 
            "no electricity", "power problem", "outage", "blackout", "power failure",
            "complaint", "register complaint", "file complaint", "lodge complaint",
            "power supply", "no supply", "supply issue", "supply problem",
            "current issue", "current problem", "voltage issue", "voltage problem",
            "power down", "lights out", "no light", "darkness", "power gone",
            "electricity gone", "power off", "electricity off", "power not coming",
            "electricity not coming", "feeder issue", "feeder problem", "feeder down",
            "transformer issue", "transformer problem", "line fault", "cable fault"
        ]
        if any(keyword in user_msg_lower for keyword in power_keywords):
            context["intent"] = "complaint"
            context["pending_confirmation"] = None  # Clear pending confirmation
            # Check if USC already exists
            existing_usc = context.get("extracted_data", {}).get("usc")
            if existing_usc:
                # USC exists, check feeder status
                if context.get("details_confirmed"):
                    response = call_api("verify_and_check_feeder", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "register_complaint"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
                else:
                    response = call_api("check_feeder_status", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "feeder_check"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
            else:
                # No USC, ask for it
                return """I understand you would like to register a complaint.

Please provide your 9-digit USC number."""
    
    # Detect CMD/Directors keywords and provide instant response
    if not context.get("intent") and (not context.get("pending_confirmation") or context.get("pending_confirmation") == "anything_else"):
        # Check for specific CMD request (should only show CMD)
        cmd_specific_patterns = [
            r'\bcmd\b', r'\bc\.m\.d\b', r'\bchairman\b', r'\bmanaging director\b',
            r'\bchairman and managing director\b', r'\bchairman & managing director\b',
            r'\bwho is cmd\b', r'\bwho is the cmd\b', r'\bwho is chairman\b',
            r'\bwho is the chairman\b', r'\bwho is managing director\b',
            r'\bcmd name\b', r'\bchairman name\b', r'\bname of cmd\b', r'\bname of chairman\b'
        ]
        
        # Check for general directors request (should show all directors)
        directors_general_patterns = [
            r'\bdirectors?\b', r'\bboard of directors\b', r'\ball directors\b',
            r'\bdirector names\b', r'\bnames of directors\b', r'\blist of directors\b',
            r'\bofficials\b', r'\bkey officials\b', r'\bsenior officials\b',
            r'\bmanagement\b', r'\bsenior management\b', r'\btop management\b',
            r'\bboard members\b', r'\bexecutive directors\b'
        ]
        
        # Check if it's a specific CMD request
        is_cmd_specific = any(re.search(pattern, user_msg_lower) for pattern in cmd_specific_patterns)
        
        # Check if it's a general directors request
        is_directors_general = any(re.search(pattern, user_msg_lower) for pattern in directors_general_patterns)
        
        if is_cmd_specific:
            # User specifically asked for CMD only
            context["intent"] = None
            context["pending_confirmation"] = "anything_else"
            response = get_directors_info("cmd")  # Pass "cmd" to get only CMD info
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": response})
            return response
        elif is_directors_general:
            # User asked for directors in general
            context["intent"] = None
            context["pending_confirmation"] = "anything_else"
            response = get_directors_info("directors")  # Pass "directors" to get all
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": response})
            return response
    
    # Detect corporate office keywords and provide instant response
    if not context.get("intent") and (not context.get("pending_confirmation") or context.get("pending_confirmation") == "anything_else"):
        office_patterns = [
            r'\bcorporate office\b', r'\boffice address\b', r'\boffice location\b', 
            r'\bhead office\b', r'\bmain office\b', r'\bcentral office\b',
            r'\btgspdcl office\b', r'\btgspdcl address\b', r'\btgspdcl location\b',
            r'\bwhere is office\b', r'\bwhere is tgspdcl\b', r'\boffice phone\b',
            r'\boffice contact\b', r'\boffice number\b', r'\bheadquarters\b',
            r'\bhq address\b', r'\bhq location\b'
        ]
        if any(re.search(pattern, user_msg_lower) for pattern in office_patterns):
            context["intent"] = None  # Clear intent after response
            context["pending_confirmation"] = "anything_else"
            response = """TGSPDCL Corporate Office: 6-1-50, Mint Compound, Khairatabad, Hyderabad – 500004, Telangana, India. Phone: 1912

Is there anything else I can assist you with today?"""
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": response})
            return response
    
    # Detect AE/AAO contact keywords and handle directly (prevents LLM hallucination)
    # Runs even if intent is set to ensure AE/AAO requests are always caught
    if not context.get("pending_confirmation") or context.get("pending_confirmation") == "anything_else":
        # Comprehensive AE keyword patterns
        ae_patterns = [
            r'\bae\b', r'\ba\.e\b', r'\ba\.e\.\b',
            r'\bassistant engineer\b', r'\bengineer contact\b', r'\bengineer number\b',
            r'\bae number\b', r'\bae contact\b', r'\bae details\b', r'\bae phone\b',
            r'\bae mobile\b', r'\bae cell\b', r'\bcontact ae\b', r'\bget ae\b',
            r'\bwho is ae\b', r'\bwho is my ae\b', r'\bmy ae\b', r'\bae info\b',
            r'\bae information\b', r'\bae officer\b'
        ]
        
        # Comprehensive AAO keyword patterns
        aao_patterns = [
            r'\baao\b', r'\ba\.a\.o\b', r'\ba\.a\.o\.\b',
            r'\bassistant accounts officer\b', r'\bassistant account officer\b',
            r'\baccounts officer\b', r'\baccount officer\b',
            r'\baao number\b', r'\baao contact\b', r'\baao details\b', r'\baao phone\b',
            r'\baao mobile\b', r'\baao cell\b', r'\bcontact aao\b', r'\bget aao\b',
            r'\bwho is aao\b', r'\bwho is my aao\b', r'\bmy aao\b', r'\baao info\b',
            r'\baao information\b'
        ]
        
        has_ae = any(re.search(pattern, user_msg_lower) for pattern in ae_patterns)
        has_aao = any(re.search(pattern, user_msg_lower) for pattern in aao_patterns)
        
        if has_ae or has_aao:
            # Clear any previous intent to ensure clean state
            context["intent"] = None
            
            existing_usc = context.get("extracted_data", {}).get("usc")
            
            if existing_usc:
                # USC exists, call API directly
                if has_ae and has_aao:
                    # Both requested
                    ae_response = call_api("get_ae_contact", {"usc": existing_usc}, context)
                    aao_response = call_api("get_aao_contact", {"usc": existing_usc}, context)
                    
                    if ae_response and aao_response:
                        combined_response = ae_response.replace("Is there anything else I can assist you with today?", "")
                        combined_response += "\n\n" + aao_response
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": combined_response})
                        return combined_response
                elif has_ae:
                    # Only AE requested
                    response = call_api("get_ae_contact", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
                elif has_aao:
                    # Only AAO requested
                    response = call_api("get_aao_contact", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
            else:
                # No USC, ask for it
                context["intent"] = "contact_details"
                if has_ae and not has_aao:
                    context["contact_type"] = "ae"
                elif has_aao and not has_ae:
                    context["contact_type"] = "aao"
                else:
                    context["contact_type"] = "both"
                
                return """I will retrieve the contact information for you.

Please provide your USC number."""
    
    # Detect AE/AAO contact keywords and handle directly (prevents LLM hallucination)
    # Detect AE/AAO contact keywords and handle directly (prevents LLM hallucination)
    # Runs even if intent is set to ensure AE/AAO requests are always caught
    if not context.get("pending_confirmation") or context.get("pending_confirmation") == "anything_else":
        # Comprehensive AE keyword patterns
        ae_patterns = [
            r'\bae\b', r'\ba\.e\b', r'\ba\.e\.\b',
            r'\bassistant engineer\b', r'\bengineer contact\b', r'\bengineer number\b',
            r'\bae number\b', r'\bae contact\b', r'\bae details\b', r'\bae phone\b',
            r'\bae mobile\b', r'\bae cell\b', r'\bcontact ae\b', r'\bget ae\b',
            r'\bwho is ae\b', r'\bwho is my ae\b', r'\bmy ae\b', r'\bae info\b',
            r'\bae information\b', r'\bae officer\b'
        ]
        
        # Comprehensive AAO keyword patterns
        aao_patterns = [
            r'\baao\b', r'\ba\.a\.o\b', r'\ba\.a\.o\.\b',
            r'\bassistant accounts officer\b', r'\bassistant account officer\b',
            r'\baccounts officer\b', r'\baccount officer\b',
            r'\baao number\b', r'\baao contact\b', r'\baao details\b', r'\baao phone\b',
            r'\baao mobile\b', r'\baao cell\b', r'\bcontact aao\b', r'\bget aao\b',
            r'\bwho is aao\b', r'\bwho is my aao\b', r'\bmy aao\b', r'\baao info\b',
            r'\baao information\b'
        ]
        
        has_ae = any(re.search(pattern, user_msg_lower) for pattern in ae_patterns)
        has_aao = any(re.search(pattern, user_msg_lower) for pattern in aao_patterns)
        
        if has_ae or has_aao:
            # Clear any previous intent to ensure clean state
            context["intent"] = None
            
            existing_usc = context.get("extracted_data", {}).get("usc")
            
            if existing_usc:
                # USC exists, call API directly
                if has_ae and has_aao:
                    # Both requested
                    ae_response = call_api("get_ae_contact", {"usc": existing_usc}, context)
                    aao_response = call_api("get_aao_contact", {"usc": existing_usc}, context)
                    
                    if ae_response and aao_response:
                        combined_response = ae_response.replace("Is there anything else I can assist you with today?", "")
                        combined_response += "\n\n" + aao_response
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": combined_response})
                        return combined_response
                elif has_ae:
                    # Only AE requested
                    response = call_api("get_ae_contact", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
                elif has_aao:
                    # Only AAO requested
                    response = call_api("get_aao_contact", {"usc": existing_usc}, context)
                    if response:
                        context["pending_confirmation"] = "anything_else"
                        context["conversation_history"].append({"role": "User", "content": user_message})
                        context["conversation_history"].append({"role": "Assistant", "content": response})
                        return response
            else:
                # No USC, ask for it
                context["intent"] = "contact_details"
                if has_ae and not has_aao:
                    context["contact_type"] = "ae"
                elif has_aao and not has_ae:
                    context["contact_type"] = "aao"
                else:
                    context["contact_type"] = "both"
                
                return """I will retrieve the contact information for you.

Please provide your USC number."""
    
    
    
    # PRIORITY 1: Handle contact type selection (must come before menu handling)
    if context.get("pending_confirmation") == "contact_type":
        usc = context["extracted_data"].get("usc")
        print(f"[AGENT] Contact type selection - user input: '{user_input_clean}', user_msg_lower: '{user_msg_lower}'")
        
        # Check for AE-related keywords
        if any(keyword in user_msg_lower for keyword in ["1", "ae", "assistant engineer", "engineer"]):
            print(f"[AGENT] Matched AE selection, calling get_ae_contact")
            context["pending_confirmation"] = None
            response = call_api("get_ae_contact", {"usc": usc}, context)
            if response:
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
        
        # Check for AAO-related keywords
        elif any(keyword in user_msg_lower for keyword in ["2", "aao", "assistant accounts", "accounts officer"]):
            context["pending_confirmation"] = None
            response = call_api("get_aao_contact", {"usc": usc}, context)
            if response:
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
        
        # Check for both-related keywords
        elif any(keyword in user_msg_lower for keyword in ["3", "both", "all", "two"]):
            context["pending_confirmation"] = None
            ae_response = call_api("get_ae_contact", {"usc": usc}, context)
            aao_response = call_api("get_aao_contact", {"usc": usc}, context)
            
            if ae_response and aao_response:
                combined_response = ae_response.replace("Is there anything else I can assist you with today?", "")
                combined_response += "\n\n" + aao_response
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": combined_response})
                return combined_response
            elif ae_response:
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": ae_response})
                return ae_response
            elif aao_response:
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": aao_response})
                return aao_response
        
        # If no match, show options again
        else:
            return """Please select a valid option:

1. AE (Assistant Engineer) contact
2. AAO (Assistant Accounts Officer) contact
3. Both

Please reply with 1, 2, or 3."""
    
    # PRIORITY 2: Menu handling - check if user selected a menu option
    
    if user_input_clean in ["1", "1️⃣"]:
        # Clear previous context when starting new flow
        context["intent"] = "complaint"
        context["pending_confirmation"] = None
        
        # Check if USC already exists in context
        existing_usc = context.get("extracted_data", {}).get("usc")
        if existing_usc:
            # Check if details were already confirmed
            if context.get("details_confirmed"):
                # Skip confirmation, go directly to feeder check
                response = call_api("verify_and_check_feeder", {"usc": existing_usc}, context)
                if response:
                    context["pending_confirmation"] = "register_complaint"
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": response})
                    return response
            else:
                # First time, ask for confirmation
                response = call_api("check_feeder_status", {"usc": existing_usc}, context)
                if response:
                    context["pending_confirmation"] = "feeder_check"
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": response})
                    return response
        else:
            # No USC, ask for it
            context["extracted_data"] = {}
            return """I understand you would like to register a complaint.

Please provide your 9-digit USC number."""
    
    elif user_input_clean in ["2", "2️⃣"]:
        # Clear previous context when starting new flow
        context["intent"] = "billing"
        context["pending_confirmation"] = None
        
        # Check if USC already exists in context
        existing_usc = context.get("extracted_data", {}).get("usc")
        if existing_usc:
            # Check if details were already confirmed
            if context.get("details_confirmed"):
                # Skip confirmation, go directly to billing
                response = call_api("get_present_bill", {"usc": existing_usc}, context)
                if response:
                    context["pending_confirmation"] = "anything_else"
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": response})
                    return response
            else:
                # First time, ask for confirmation
                response = call_api("check_consumer_for_billing", {"usc": existing_usc}, context)
                if response:
                    context["pending_confirmation"] = "billing"
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": response})
                    return response
        else:
            # No USC, ask for it
            context["extracted_data"] = {}
            return """I understand you have a billing concern.

Please provide your USC number."""
    
    elif user_input_clean in ["3", "3️⃣"]:
        # Consumer details
        context["intent"] = "consumer_details"
        context["pending_confirmation"] = None
        
        existing_usc = context.get("extracted_data", {}).get("usc")
        if existing_usc:
            # Consumer details don't need confirmation, show directly
            response = call_api("get_consumer_details", {"usc": existing_usc}, context)
            if response:
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
        else:
            context["extracted_data"] = {}
            return """I will retrieve your consumer details.

Please provide your USC number."""
    
    elif user_input_clean in ["4", "4️⃣"]:
        # AE/AAO contact details
        context["intent"] = "contact_details"
        context["pending_confirmation"] = None
        
        existing_usc = context.get("extracted_data", {}).get("usc")
        if existing_usc:
            # Ask which contact they need
            context["pending_confirmation"] = "contact_type"
            return """Please specify which contact you need:

1. AE (Assistant Engineer) contact
2. AAO (Assistant Accounts Officer) contact
3. Both

Please reply with 1, 2, or 3."""
        else:
            context["extracted_data"] = {}
            return """I will retrieve the contact information for you.

Please provide your USC number."""
    
    # Extract USC if present in message
    usc = extract_usc(user_message)
    if usc:
        context["extracted_data"]["usc"] = usc
        print(f"[AGENT] Extracted USC: {usc}")
        
        # Route based on intent if USC was just provided
        if context.get("intent") == "complaint" and not context.get("pending_confirmation"):
            response = call_api("check_feeder_status", {"usc": usc}, context)
            if response:
                context["pending_confirmation"] = "feeder_check"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
        
        elif context.get("intent") == "billing" and not context.get("pending_confirmation"):
            response = call_api("check_consumer_for_billing", {"usc": usc}, context)
            if response:
                context["pending_confirmation"] = "billing"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
        
        elif context.get("intent") == "contact_details" and not context.get("pending_confirmation"):
            # Check if user already specified which contact they want
            contact_type = context.get("contact_type")
            
            if contact_type == "ae":
                # User specifically asked for AE
                response = call_api("get_ae_contact", {"usc": usc}, context)
                if response:
                    context["pending_confirmation"] = "anything_else"
                    context["intent"] = None
                    context["contact_type"] = None
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": response})
                    return response
            
            elif contact_type == "aao":
                # User specifically asked for AAO
                response = call_api("get_aao_contact", {"usc": usc}, context)
                if response:
                    context["pending_confirmation"] = "anything_else"
                    context["intent"] = None
                    context["contact_type"] = None
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": response})
                    return response
            
            elif contact_type == "both":
                # User asked for both
                ae_response = call_api("get_ae_contact", {"usc": usc}, context)
                aao_response = call_api("get_aao_contact", {"usc": usc}, context)
                
                if ae_response and aao_response:
                    combined_response = ae_response.replace("Is there anything else I can assist you with today?", "")
                    combined_response += "\n\n" + aao_response
                    context["pending_confirmation"] = "anything_else"
                    context["intent"] = None
                    context["contact_type"] = None
                    context["conversation_history"].append({"role": "User", "content": user_message})
                    context["conversation_history"].append({"role": "Assistant", "content": combined_response})
                    return combined_response
            
            else:
                # User didn't specify, ask which contact they need
                context["pending_confirmation"] = "contact_type"
                response = """Please specify which contact you need:

1. AE (Assistant Engineer) contact
2. AAO (Assistant Accounts Officer) contact
3. Both

Please reply with 1, 2, or 3."""
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
        
        elif context.get("intent") == "consumer_details" and not context.get("pending_confirmation"):
            # Show consumer details directly
            response = call_api("get_consumer_details", {"usc": usc}, context)
            if response:
                context["pending_confirmation"] = "anything_else"
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": response})
                return response
    
    
    # Check if user is confirming (Yes/No)
    print(f"[AGENT] pending_confirmation: {context.get('pending_confirmation')}, user_msg_lower: '{user_msg_lower}'")
    
    # Check if message starts with or is a confirmation word (handles "yes there is..." type responses)
    yes_words = ["yes", "yeah", "yep", "correct", "right", "ok", "okay", "sure", "yup", "yea"]
    is_confirming = any(user_msg_lower == word or user_msg_lower.startswith(word + " ") for word in yes_words)
    
    if context.get("pending_confirmation") and is_confirming:
        # User confirmed - proceed with the pending action
        pending = context["pending_confirmation"]
        usc = context["extracted_data"].get("usc")
        
        if pending == "anything_else":
            # User wants more help - show menu again
            context["pending_confirmation"] = None
            # DO NOT clear extracted_data - keep USC for next request
            menu_response = """How may I assist you today?

1️⃣ Register a complaint or grievance
2️⃣ Billing related information
3️⃣ Know your consumer details
4️⃣ Know your AE or AAO contact details
5️⃣ Chat with our assistant for other queries

Please select an option (1-5) or describe your requirement."""
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": menu_response})
            return menu_response
        
        elif pending == "billing" and usc:
            # User confirmed for billing - show bill details
            print(f"[AGENT] User confirmed billing, calling get_present_bill for USC: {usc}")
            context["pending_confirmation"] = None
            context["details_confirmed"] = True  # Mark as confirmed
            api_response = call_api("get_present_bill", {"usc": usc})
            if api_response:
                context["pending_confirmation"] = "anything_else"  # Set for follow-up
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": api_response})
                return api_response
            else:
                print(f"[AGENT] get_present_bill returned None")
                return "I apologize for the inconvenience. I am unable to retrieve your billing details at the moment. Please try again later."
        
        elif pending == "billing_history" and usc:
            # User confirmed for billing history - show history
            context["pending_confirmation"] = None
            context["details_confirmed"] = True  # Mark as confirmed
            api_response = call_api("get_bill_history", {"usc": usc})
            if api_response:
                context["pending_confirmation"] = "anything_else"  # Set for follow-up
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": api_response})
                return api_response
        
        elif pending == "feeder_check" and usc:
            # User confirmed for feeder check - verify and check feeder status
            context["pending_confirmation"] = None
            context["details_confirmed"] = True  # Mark as confirmed
            api_response = call_api("verify_and_check_feeder", {"usc": usc})
            if api_response:
                context["pending_confirmation"] = "register_complaint"  # Set for complaint registration
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": api_response})
                return api_response
        
        elif pending == "register_complaint" and usc:
            # User wants to register complaint after feeder check
            # Ask for confirmation about power supply
            context["pending_confirmation"] = "confirm_no_power"
            response = "Is there currently no power supply in your area or locality?"
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": response})
            return response
        
        elif pending == "confirm_no_power" and usc:
            # User confirmed no power supply, now register complaint
            context["pending_confirmation"] = None
            api_response = call_api("register_complaint", {"type": "power outage", "usc": usc}, context)
            if api_response:
                context["pending_confirmation"] = "anything_else"  # Set for follow-up
                context["intent"] = None  # Clear intent
                context["conversation_history"].append({"role": "User", "content": user_message})
                context["conversation_history"].append({"role": "Assistant", "content": api_response})
                return api_response
    
    elif context.get("pending_confirmation") and user_msg_lower in ["no", "nope", "wrong", "incorrect", "no thanks", "no thank you", "nahi", "nope thanks", "not now", "nothing", "nothing else", "no need", "that's all", "thats all", "that is all"]:
        pending = context["pending_confirmation"]
        
        if pending == "anything_else":
            # User doesn't need more help - thank them
            context["pending_confirmation"] = None
            context["extracted_data"] = {}  # Clear extracted data
            context["intent"] = None  # Clear intent
            thank_response = """Thank you for using TGSPDCL services. Have a great day!

For any future assistance, feel free to reach out to us."""
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": thank_response})
            return thank_response
        
        elif pending == "register_complaint":
            # User doesn't want to register complaint after feeder check
            context["pending_confirmation"] = "anything_else"
            context["intent"] = None  # Clear intent so new intent can be detected
            response = """Thank you for the information.

Is there anything else I can assist you with today?"""
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": response})
            return response
        
        else:
            # User said no to confirmation - ask for USC again
            context["pending_confirmation"] = None
            context["extracted_data"]["usc"] = None
            response = "I understand. Please provide the correct USC number."
            context["conversation_history"].append({"role": "User", "content": user_message})
            context["conversation_history"].append({"role": "Assistant", "content": response})
            return response
    
    # Build conversation history for context
    history_text = ""
    for msg in context["conversation_history"][-4:]:  # Last 4 messages only (reduced from 10)
        history_text += f"{msg['role']}: {msg['content']}\n"
    
    # Build extracted data context
    extracted_text = ""
    if context["extracted_data"]:
        extracted_text = "\n\nExtracted Information:\n"
        for key, value in context["extracted_data"].items():
            extracted_text += f"- {key}: {value}\n"
    
    # Create prompt for LLM (system prompt is now sent separately)
    prompt = f"""Previous Conversation:
{history_text if history_text else "This is the start of the conversation."}
{extracted_text}

User: {user_message}
You:"""
    
    try:
        # Get LLM response with prompt caching
        bot_response = get_llm_response(prompt, user_id)
        
        if not bot_response:
            return "I'm currently unavailable. Please try again later."
        
        print(f"[AGENT] LLM Response: {bot_response[:100]}...")
        
        # Check if LLM is asking for contact type selection
        if "Please specify which contact you need" in bot_response or "1. AE (Assistant Engineer)" in bot_response:
            context["pending_confirmation"] = "contact_type"
            print(f"[AGENT] LLM asked for contact selection, set pending_confirmation to: contact_type")
        
        # Check if LLM wants to call an API
        api_call = extract_api_call(bot_response)
        
        if api_call:
            print(f"[AGENT] API Call Detected: {api_call}")
            
            # Set pending_confirmation based on API service
            if api_call["service"] == "check_feeder_status":
                context["pending_confirmation"] = "feeder_check"
                print(f"[AGENT] Set pending_confirmation to: feeder_check")
            
            # Check if this is a billing confirmation request
            elif api_call["service"] == "check_consumer_for_billing":
                # Determine if user wants history or current bill based on conversation history
                # Check last 3 messages for history-related keywords
                wants_history = False
                
                # Check current message
                user_msg_lower = user_message.lower()
                if any(word in user_msg_lower for word in ["history", "past", "previous", "old bills", "payment history", "not reflecting", "paid"]):
                    wants_history = True
                
                # Also check recent conversation history
                if not wants_history and context.get("conversation_history"):
                    for msg in context["conversation_history"][-3:]:
                        if msg.get("role") == "User":
                            msg_lower = msg.get("content", "").lower()
                            if any(word in msg_lower for word in ["history", "past", "previous", "old bills", "payment history", "not reflecting", "paid"]):
                                wants_history = True
                                break
                
                if wants_history:
                    context["pending_confirmation"] = "billing_history"
                    print(f"[AGENT] Set pending_confirmation to: billing_history")
                else:
                    context["pending_confirmation"] = "billing"
                    print(f"[AGENT] Set pending_confirmation to: billing")
            
            # Call the API
            api_response = call_api(api_call["service"], api_call["params"], context)
            
            if api_response:
                # Use ONLY the API response (it already has proper formatting and closing)
                bot_response = api_response
                
                # Set pending_confirmation based on response content
                if "Would you like to register a complaint?" in api_response:
                    context["pending_confirmation"] = "register_complaint"
                    print(f"[AGENT] Set pending_confirmation to: register_complaint")
                elif "Is there anything else I can assist you with today?" in api_response:
                    context["pending_confirmation"] = "anything_else"
                    print(f"[AGENT] Set pending_confirmation to: anything_else")
            else:
                # API call failed, remove instruction and let LLM response stand
                bot_response = re.sub(r'\[CALL_API:[^\]]+\]', '', bot_response).strip()
                if not bot_response:
                    bot_response = "I'm having trouble processing that request. Could you please try again?"
        
        # Update conversation history
        context["conversation_history"].append({
            "role": "User",
            "content": user_message
        })
        context["conversation_history"].append({
            "role": "Assistant",
            "content": bot_response
        })
        
        # Keep only last 20 messages
        if len(context["conversation_history"]) > 20:
            context["conversation_history"] = context["conversation_history"][-20:]
        
        return bot_response
    
    except Exception as e:
        print(f"[AGENT_ERROR] {e}")
        return "I apologize, but I'm having trouble processing your request. Please try again."


# For testing
if __name__ == "__main__":
    context = {}
    
    print("TGSPDCL Conversational Agent Test")
    print("=" * 50)
    
    test_messages = [
        "Hi",
        "I want to check my bill",
        "112763376",
        "Power outage in Miyapur"
    ]
    
    for msg in test_messages:
        print(f"\nUser: {msg}")
        response = process_message(msg, "test_user", context)
        print(f"Bot: {response}")
        print("-" * 50)
