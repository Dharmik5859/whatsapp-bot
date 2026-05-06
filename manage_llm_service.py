#!/usr/bin/env python3
"""
Manage Ollama LLM Service
This script starts/stops Ollama server and manages the Qwen2.5-3B model

Usage:
    python manage_llm_service.py start   - Start the LLM service
    python manage_llm_service.py stop    - Stop the LLM service
    python manage_llm_service.py status  - Check service status
    python manage_llm_service.py restart - Restart the service
"""

import os
import sys
import time
import subprocess

MODEL_NAME = "qwen2.5:3b"
OLLAMA_PORT = "50052"
OLLAMA_HOST = f"0.0.0.0:{OLLAMA_PORT}"

def print_header(text):
    """Print formatted header"""
    print(f"\n{'='*50}")
    print(f"  {text}")
    print(f"{'='*50}\n")

def is_ollama_running():
    """Check if Ollama is already running"""
    try:
        result = subprocess.run(
            ["pgrep", "-x", "ollama"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except Exception:
        return False

def get_ollama_pid():
    """Get Ollama process ID"""
    try:
        result = subprocess.run(
            ["pgrep", "-x", "ollama"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None
    except Exception:
        return None

def is_model_downloaded():
    """Check if model is already downloaded"""
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True
        )
        return MODEL_NAME in result.stdout
    except Exception:
        return False

def download_model():
    """Download the model"""
    print(f"⬇️  Downloading model '{MODEL_NAME}'...")
    print(f"   This will take a few minutes (~6GB download)...\n")
    
    # Set environment variable for ollama pull
    env = os.environ.copy()
    env["OLLAMA_HOST"] = f"localhost:{OLLAMA_PORT}"
    
    try:
        subprocess.run(
            ["ollama", "pull", MODEL_NAME],
            check=True,
            env=env
        )
        print(f"\n✅ Model downloaded successfully!")
        return True
    except subprocess.CalledProcessError:
        print(f"\n❌ Failed to download model. Please check your internet connection.")
        return False
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return False

def start_ollama_server():
    """Start Ollama server in background"""
    print(f"🔄 Starting Ollama server on port {OLLAMA_PORT}...")
    
    # Set environment variables
    env = os.environ.copy()
    env["OLLAMA_HOST"] = OLLAMA_HOST
    env["OLLAMA_KEEP_ALIVE"] = "24h"  # Keep model loaded for 24 hours
    
    try:
        # Start Ollama in background
        with open("ollama.log", "w") as log_file:
            process = subprocess.Popen(
                ["ollama", "serve"],
                stdout=log_file,
                stderr=log_file,
                env=env,
                start_new_session=True
            )
        
        # Wait for server to start
        print("   Waiting for server to start...")
        time.sleep(5)  # Increased wait time for server to be fully ready
        
        # Check if it's running
        if is_ollama_running():
            pid = get_ollama_pid()
            print(f"✅ Ollama server started successfully!")
            print(f"   PID: {pid}")
            print(f"   Port: {OLLAMA_PORT}")
            print(f"   Keep Alive: 24h (model stays in memory)")
            print(f"   Log file: ollama.log")
            return True
        else:
            print(f"❌ Failed to start Ollama server.")
            print(f"   Check ollama.log for details.")
            return False
            
    except Exception as e:
        print(f"❌ Error starting server: {e}")
        return False

def show_models():
    """Show available models"""
    try:
        print("\n📊 Available models:")
        subprocess.run(["ollama", "list"])
    except Exception:
        pass

def stop_ollama():
    """Stop Ollama service"""
    if not is_ollama_running():
        print("ℹ️  Ollama is not running.")
        return True
    
    pid = get_ollama_pid()
    print(f"📍 Found Ollama process: PID {pid}")
    
    try:
        # Try graceful shutdown first
        print("   Stopping Ollama gracefully...")
        result = subprocess.run(["pkill", "ollama"], capture_output=True)
        
        # If permission denied, try with sudo
        if result.returncode != 0:
            print("   Permission denied. Trying with sudo...")
            subprocess.run(["sudo", "pkill", "ollama"], check=True)
        
        # Wait for it to stop
        time.sleep(2)
        
        # Check if stopped
        if not is_ollama_running():
            print("✅ Ollama service stopped successfully!")
            return True
        
        # Force stop if still running
        print("⚠️  Ollama still running. Forcing stop...")
        result = subprocess.run(["pkill", "-9", "ollama"], capture_output=True)
        
        # If permission denied, try with sudo
        if result.returncode != 0:
            subprocess.run(["sudo", "pkill", "-9", "ollama"], check=True)
        
        time.sleep(1)
        
        if not is_ollama_running():
            print("✅ Ollama service force-stopped!")
            return True
        else:
            print("❌ Failed to stop Ollama. Please check manually.")
            return False
            
    except Exception as e:
        print(f"❌ Error stopping Ollama: {e}")
        return False

def start_service():
    """Start the LLM service"""
    print_header("🚀 Starting Ollama LLM Service")
    
    # Check if Ollama is already running
    if is_ollama_running():
        pid = get_ollama_pid()
        print(f"⚠️  Ollama is already running!")
        print(f"   PID: {pid}")
        print(f"\nTo restart, run:")
        print(f"   python manage_llm_service.py restart")
        return False
    
    # Start Ollama server FIRST
    print(f"� Starting Ollama server on port {OLLAMA_PORT}...")
    if not start_ollama_server():
        return False
    
    # THEN check if model is downloaded
    print(f"\n📦 Checking if model '{MODEL_NAME}' is downloaded...")
    
    if not is_model_downloaded():
        if not download_model():
            return False
    else:
        print(f"✅ Model '{MODEL_NAME}' is already downloaded.")
    
    # Show available models
    show_models()
    
    # Success message
    print_header("🎯 LLM Service is Ready!")
    print(f"API endpoint: http://localhost:{OLLAMA_PORT}/v1")
    print(f"\nTo stop the service, run:")
    print(f"   python manage_llm_service.py stop")
    print()
    return True

def stop_service():
    """Stop the LLM service"""
    print_header("🛑 Stopping Ollama LLM Service")
    
    if stop_ollama():
        print("\n✅ Service stopped successfully.\n")
        return True
    else:
        print("\n❌ Failed to stop service.\n")
        return False

def check_status():
    """Check service status"""
    print_header("📊 Ollama LLM Service Status")
    
    if is_ollama_running():
        pid = get_ollama_pid()
        print(f"✅ Status: RUNNING")
        print(f"   PID: {pid}")
        print(f"   Port: {OLLAMA_PORT}")
        print(f"   API: http://localhost:{OLLAMA_PORT}/v1")
        
        # Show models
        show_models()
    else:
        print(f"❌ Status: NOT RUNNING")
        print(f"\nTo start the service, run:")
        print(f"   python manage_llm_service.py start")
    
    print()

def restart_service():
    """Restart the LLM service"""
    print_header("🔄 Restarting Ollama LLM Service")
    
    # Stop if running
    if is_ollama_running():
        print("Stopping current service...")
        if not stop_ollama():
            return False
        print()
    
    # Start service
    return start_service()

def show_usage():
    """Show usage information"""
    print("""
Manage Ollama LLM Service
=========================

Usage:
    python manage_llm_service.py start   - Start the LLM service
    python manage_llm_service.py stop    - Stop the LLM service
    python manage_llm_service.py status  - Check service status
    python manage_llm_service.py restart - Restart the service

Examples:
    # Start the service
    python manage_llm_service.py start
    
    # Check if it's running
    python manage_llm_service.py status
    
    # Stop the service
    python manage_llm_service.py stop
    """)

def main():
    if len(sys.argv) < 2:
        show_usage()
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    try:
        if command == "start":
            success = start_service()
            sys.exit(0 if success else 1)
        
        elif command == "stop":
            success = stop_service()
            sys.exit(0 if success else 1)
        
        elif command == "status":
            check_status()
            sys.exit(0)
        
        elif command == "restart":
            success = restart_service()
            sys.exit(0 if success else 1)
        
        else:
            print(f"❌ Unknown command: {command}")
            show_usage()
            sys.exit(1)
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
