# TGSPDCL WhatsApp Conversational Bot 🤖⚡

An intelligent WhatsApp-based customer service chatbot for **TGSPDCL** (Telangana Southern Power Distribution Company Limited) that helps customers with electricity-related queries using AI-powered natural language understanding.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104.1-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 🌟 Features

- **💬 Natural Language Conversations** - AI-powered chatbot using Ollama LLM (Qwen2.5-3B)
- **💰 Billing Information** - Check current bill, bill history, and payment status
- **⚡ Power Outage Reporting** - Check feeder status and register complaints
- **👤 Consumer Details** - View account information and connection details
- **📞 Contact Information** - Get AE/AAO contact numbers instantly
- **🎫 Complaint Registration** - Automated ticket creation in TMS system
- **🔄 Session Management** - Context-aware multi-turn conversations
- **📱 WhatsApp Integration** - Seamless communication via Twilio

## 🏗️ Architecture

```
┌─────────────┐      ┌──────────────┐      ┌─────────────────┐
│   WhatsApp  │─────▶│  Twilio API  │─────▶│  FastAPI Server │
│    Users    │◀─────│   Webhook    │◀─────│   (main.py)     │
└─────────────┘      └──────────────┘      └────────┬────────┘
                                                     │
                                    ┌────────────────┼────────────────┐
                                    │                │                │
                            ┌───────▼──────┐  ┌─────▼─────┐  ┌──────▼──────┐
                            │  LLM Agent   │  │  Session  │  │   Twilio    │
                            │ (Ollama AI)  │  │  Manager  │  │   Client    │
                            └───────┬──────┘  └───────────┘  └─────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    │               │               │
            ┌───────▼──────┐ ┌─────▼─────┐ ┌──────▼──────┐
            │  Billing API │ │ Consumer  │ │  Feeder API │
            │    (SOAP)    │ │ API (REST)│ │   (SOAP)    │
            └──────────────┘ └───────────┘ └─────────────┘
```

## 📁 Project Structure

```
tgspdcl-whatsapp-bot/
├── main.py                              # FastAPI server & webhook handler
├── tgspdcl_conversational_agent.py      # Core AI agent with LLM
├── twilio_whatsapp.py                   # Twilio WhatsApp client
├── manage_llm_service.py                # Ollama LLM service manager
├── services/                            # Backend API integrations
│   ├── billing_api.py                   # Bill history & current bill (SOAP)
│   ├── consumer_api.py                  # Consumer details (REST)
│   ├── feeder_api.py                    # Power status (SOAP)
│   ├── ae_api.py                        # AE contact (REST)
│   ├── aao_api.py                       # AAO contact (REST)
│   └── tms_api.py                       # Ticket management (REST)
├── requirements.txt                     # Python dependencies
├── .env.example                         # Environment variables template
└── README.md                            # This file
```

## 🚀 Getting Started

### Prerequisites

- Python 3.8+
- [Ollama](https://ollama.ai/) (for local LLM)
- Twilio Account with WhatsApp enabled
- ngrok (for local development)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/tgspdcl-whatsapp-bot.git
   cd tgspdcl-whatsapp-bot
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Install Ollama and download model**
   ```bash
   # Install Ollama from https://ollama.ai/
   
   # Pull the Qwen2.5-3B model
   ollama pull qwen2.5:3b
   ```

5. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

### Configuration

Edit `.env` file with your credentials:

```env
# Twilio WhatsApp API
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_WHATSAPP_NUMBER=whatsapp:+1234567890

# Server Configuration
HOST=0.0.0.0
PORT=8005
SESSION_TIMEOUT_MINUTES=30

# AI Configuration
USE_LOCAL_LLM=false
CUSTOM_LLM_BASE_URL=http://localhost:50052/v1
CUSTOM_LLM_MODEL=qwen2.5:3b

# TGSPDCL API Configuration (configure with your backend APIs)
BILLING_SOAP_URL=http://your-api-server/services/VoiceChatService
CONSUMER_API_URL=http://your-api-server/api/consumer
# ... (see .env.example for all options)
```

### Running the Application

1. **Start Ollama LLM service**
   ```bash
   python manage_llm_service.py start
   ```

2. **Start FastAPI server**
   ```bash
   python main.py
   ```

3. **Expose via ngrok (for development)**
   ```bash
   ngrok http 8005
   ```

4. **Configure Twilio webhook**
   - Go to Twilio Console → WhatsApp Sandbox
   - Set webhook URL: `https://your-ngrok-url.ngrok.io/webhook`

## 💬 Usage Examples

### User Conversations

**Billing Query:**
```
User: Hi, I want to check my bill
Bot: Please provide your USC number.
User: 123456789
Bot: [Shows bill details with amount, due date, payment status]
```

**Power Outage:**
```
User: No power in my area
Bot: Please provide your 9-digit USC number.
User: 123456789
Bot: [Checks feeder status and offers to register complaint]
```

**Contact Information:**
```
User: I need AE contact
Bot: Please provide your USC number.
User: 123456789
Bot: AE Contact Number: +91-XXXXXXXXXX
```

## 🛠️ Technologies Used

- **FastAPI** - Modern web framework for building APIs
- **Ollama + Qwen2.5-3B** - Local LLM for natural language understanding
- **Twilio API** - WhatsApp messaging integration
- **Zeep** - SOAP client for legacy APIs
- **Python-dotenv** - Environment variable management
- **Uvicorn** - ASGI server

## 🔒 Security Features

- ✅ Environment variables for sensitive data
- ✅ SSL verification disabled only for internal APIs
- ✅ Session timeout management (30 minutes)
- ✅ Input validation for USC numbers
- ✅ Error handling with fallback responses
- ✅ No credentials stored in code

## 📊 API Endpoints

### FastAPI Endpoints

- `GET /` - Health check
- `POST /webhook` - Twilio WhatsApp webhook
- `GET /messages` - View received messages
- `GET /sessions` - View active sessions
- `POST /cleanup` - Manual session cleanup

## 🧪 Testing

```bash
# Run the test conversation
python tgspdcl_conversational_agent.py
```

## 📈 Performance

- **Response Time**: < 2 seconds (with local LLM)
- **Session Management**: Automatic cleanup every 5 minutes
- **Message Handling**: Supports messages up to 1500 characters
- **Concurrent Users**: Handles multiple sessions simultaneously

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 👨‍💻 Author

**Your Name**
- GitHub: [@yourusername](https://github.com/yourusername)
- LinkedIn: [Your LinkedIn](https://linkedin.com/in/yourprofile)

## 🙏 Acknowledgments

- TGSPDCL for the use case and API access
- Ollama team for the excellent local LLM framework
- Twilio for WhatsApp Business API
- FastAPI community for the amazing framework

## 📞 Support

For support, email your.email@example.com or open an issue in the repository.

---

⭐ If you find this project useful, please consider giving it a star!
