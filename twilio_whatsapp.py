import os
from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

# Load Twilio configuration from .env
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")

class TwilioWhatsAppClient:
    def __init__(self):
        self.account_sid = TWILIO_ACCOUNT_SID
        self.auth_token = TWILIO_AUTH_TOKEN
        self.whatsapp_number = TWILIO_WHATSAPP_NUMBER  # e.g., 'whatsapp:+14155238886'
        self.client = Client(self.account_sid, self.auth_token)
    
    def send_message(self, to_number: str, message: str):
        """Send WhatsApp message via Twilio with retry logic and message splitting"""
        import time
        
        # Ensure the to_number has the whatsapp: prefix
        if not to_number.startswith('whatsapp:'):
            to_number = f'whatsapp:{to_number}'
        
        # WhatsApp has a 1600 character limit
        MAX_LENGTH = 1500  # Leave some buffer
        
        # Split message if too long
        if len(message) > MAX_LENGTH:
            print(f"⚠️ Message too long ({len(message)} chars), splitting into parts...")
            messages = self._split_message(message, MAX_LENGTH)
        else:
            messages = [message]
        
        # Send each part
        for i, msg_part in enumerate(messages):
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    message_obj = self.client.messages.create(
                        body=msg_part,
                        from_=self.whatsapp_number,
                        to=to_number
                    )
                    print(f"✅ Message part {i+1}/{len(messages)} sent successfully. SID: {message_obj.sid}")
                    
                    # Small delay between messages if sending multiple parts
                    if i < len(messages) - 1:
                        time.sleep(1)
                    
                    break  # Success, exit retry loop
                    
                except Exception as e:
                    print(f"❌ Attempt {attempt + 1} failed: {e}")
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 2  # 2, 4, 6 seconds
                        print(f"⏳ Retrying in {wait_time} seconds...")
                        time.sleep(wait_time)
                    else:
                        print(f"❌ All {max_retries} attempts failed for part {i+1}. Message not sent.")
                        return None
        
        return message_obj.sid if messages else None
    
    def _split_message(self, message: str, max_length: int):
        """Split a long message into smaller parts at natural break points"""
        if len(message) <= max_length:
            return [message]
        
        parts = []
        current_part = ""
        
        # Split by paragraphs first (double newline)
        paragraphs = message.split('\n\n')
        
        for para in paragraphs:
            # If adding this paragraph exceeds limit, save current part and start new
            if len(current_part) + len(para) + 2 > max_length:
                if current_part:
                    parts.append(current_part.strip())
                    current_part = para
                else:
                    # Single paragraph is too long, split by lines
                    lines = para.split('\n')
                    for line in lines:
                        if len(current_part) + len(line) + 1 > max_length:
                            if current_part:
                                parts.append(current_part.strip())
                            current_part = line
                        else:
                            current_part += '\n' + line if current_part else line
            else:
                current_part += '\n\n' + para if current_part else para
        
        # Add remaining part
        if current_part:
            parts.append(current_part.strip())
        
        return parts
