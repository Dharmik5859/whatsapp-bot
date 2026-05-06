from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uvicorn
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from twilio_whatsapp import TwilioWhatsAppClient
from tgspdcl_conversational_agent import process_message as tgspdcl_process_message
import json
import asyncio
from typing import Dict, Any

load_dotenv()

# Load configuration from .env
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8005))
SESSION_TIMEOUT_MINUTES = int(os.getenv("SESSION_TIMEOUT_MINUTES", 30))

# Store for messages (in production, use a database)
messages_store = []

# Store user context for TGSPDCL conversations (per phone number)
# Structure: {phone_number: {"context": {...}, "last_activity": datetime}}
user_contexts: Dict[str, Dict[str, Any]] = {}

# Store active WebSocket connections
active_connections = []

# Initialize WhatsApp client
whatsapp_client = TwilioWhatsAppClient()

def cleanup_inactive_sessions():
    """Remove sessions that have been inactive for more than SESSION_TIMEOUT_MINUTES"""
    current_time = datetime.now()
    timeout_threshold = timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    
    inactive_users = []
    for phone_number, session_data in user_contexts.items():
        last_activity = session_data.get("last_activity")
        if last_activity and (current_time - last_activity) > timeout_threshold:
            inactive_users.append(phone_number)
    
    for phone_number in inactive_users:
        print(f"🧹 Cleaning up inactive session for: {phone_number}")
        del user_contexts[phone_number]
    
    if inactive_users:
        print(f"🧹 Cleaned up {len(inactive_users)} inactive session(s)")
    
    return len(inactive_users)


async def periodic_cleanup():
    """Background task to periodically clean up inactive sessions"""
    while True:
        await asyncio.sleep(300)  # Run every 5 minutes
        cleanup_inactive_sessions()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown"""
    # Startup
    task = asyncio.create_task(periodic_cleanup())
    print(f"🚀 Session cleanup task started (timeout: {SESSION_TIMEOUT_MINUTES} minutes)")
    yield
    # Shutdown
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("🛑 Session cleanup task stopped")


app = FastAPI(title="TGSPDCL WhatsApp Bot", version="1.0.0", lifespan=lifespan)

# Store for messages (in production, use a database)
messages_store = []

# Store user context for TGSPDCL conversations (per phone number)
# Structure: {phone_number: {"context": {...}, "last_activity": datetime}}
user_contexts: Dict[str, Dict[str, Any]] = {}

# Store active WebSocket connections
active_connections = []

# Initialize WhatsApp client
whatsapp_client = TwilioWhatsAppClient()


@app.get("/")
async def root():
    return {
        "message": "TGSPDCL WhatsApp Bot is running",
        "status": "active",
        "active_sessions": len(user_contexts),
        "session_timeout_minutes": SESSION_TIMEOUT_MINUTES
    }

@app.post("/")
async def root_post(request: Request):
    """Redirect POST requests to webhook handler"""
    return await receive_whatsapp_message(request)

@app.post("/webhook")
async def receive_whatsapp_message(request: Request):
    """Receive WhatsApp messages from Twilio"""
    try:
        # Get form data (Twilio sends form-encoded data, not JSON)
        form_data = await request.form()
        
        print(f"📨 Received webhook data: {dict(form_data)}")
        
        # Extract Twilio message data
        message_data = {
            "id": form_data.get("MessageSid", ""),
            "from": form_data.get("From", ""),
            "to": form_data.get("To", ""),
            "body": form_data.get("Body", ""),
            "timestamp": datetime.now().isoformat(),
            "type": "text"
        }
        
        print(f"📝 Processed message: {message_data}")
        messages_store.append(message_data)
        
        # Process with TGSPDCL Conversational Agent
        try:
            phone_number = message_data["from"].replace("whatsapp:", "")
            print(f"📞 Processing for: {phone_number}")
            
            # Get or initialize user context with timestamp
            if phone_number not in user_contexts:
                user_contexts[phone_number] = {
                    "context": {
                        "conversation_history": [],
                        "extracted_data": {}
                    },
                    "last_activity": datetime.now()
                }
            else:
                # Update last activity timestamp
                user_contexts[phone_number]["last_activity"] = datetime.now()
            
            # Process message through TGSPDCL Conversational Agent
            agent_response = tgspdcl_process_message(
                user_message=message_data["body"],
                user_id=phone_number,
                context=user_contexts[phone_number]["context"]
            )
            print(f"🤖 TGSPDCL Agent response: {agent_response}")
            
            # Send response via WhatsApp
            result = whatsapp_client.send_message(phone_number, agent_response)
            print(f"📤 Send result: {result}")
            print(f"✅ Response sent to {phone_number}")
            
        except Exception as e:
            print(f"❌ Error processing message: {e}")
            import traceback
            traceback.print_exc()
            
            # Fallback response
            try:
                whatsapp_client.send_message(
                    phone_number,
                    "I apologize for the inconvenience. Please try again or call customer care at 1912."
                )
            except:
                pass
        
        return JSONResponse(content={"status": "success"})
    
    except Exception as e:
        print(f"❌ Error processing webhook: {e}")
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.get("/messages")
async def get_messages():
    """Get all received messages"""
    return {"messages": messages_store}


@app.get("/sessions")
async def get_sessions():
    """Get active session information"""
    sessions_info = []
    current_time = datetime.now()
    
    for phone_number, session_data in user_contexts.items():
        last_activity = session_data.get("last_activity")
        inactive_duration = (current_time - last_activity).total_seconds() / 60 if last_activity else 0
        
        sessions_info.append({
            "phone_number": phone_number,
            "last_activity": last_activity.isoformat() if last_activity else None,
            "inactive_minutes": round(inactive_duration, 2),
            "message_count": len(session_data.get("context", {}).get("conversation_history", []))
        })
    
    return {
        "active_sessions": len(user_contexts),
        "session_timeout_minutes": SESSION_TIMEOUT_MINUTES,
        "sessions": sessions_info
    }


@app.post("/cleanup")
async def manual_cleanup():
    """Manually trigger session cleanup"""
    cleaned = cleanup_inactive_sessions()
    return {
        "status": "success",
        "cleaned_sessions": cleaned,
        "remaining_sessions": len(user_contexts)
    }

if __name__ == "__main__":
    print("🚀 Starting TGSPDCL WhatsApp Bot...")
    print(f"📡 Server running on {HOST}:{PORT}")
    uvicorn.run(app, host=HOST, port=PORT)