# telegram_agent.py
# Telegram bot that processes messages through the Agent, stores results in Google Sheets, and emails the link

import asyncio
import yaml
import json
import time
from core.loop import AgentLoop
from core.session import MultiMCP
from core.context import AgentProfile, AgentContext
from modules.credentials import CredentialManager
import requests
from typing import Optional
from datetime import datetime

def log(stage: str, msg: str):
    """Simple timestamped console logger."""
    import datetime
    now = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] [{stage}] {msg}")


def get_telegram_bot_token() -> Optional[str]:
    """Get Telegram bot token using credential manager"""
    return CredentialManager.get_telegram_token()


def get_telegram_updates(offset: int = 0, limit: int = 10):
    """Get updates from Telegram bot"""
    bot_token = get_telegram_bot_token()
    if not bot_token:
        log("error", "Telegram bot token not found")
        return []
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getUpdates"
        params = {
            "offset": offset,
            "limit": limit,
            "timeout": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        if result.get("ok"):
            return result.get("result", [])
        return []
    except Exception as e:
        log("error", f"Failed to get Telegram updates: {e}")
        return []


def send_telegram_message(chat_id: str, message: str):
    """Send a message via Telegram bot"""
    bot_token = get_telegram_bot_token()
    if not bot_token:
        log("error", "Telegram bot token not found")
        return False
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML"
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("ok"):
            return True
        else:
            log("error", f"Failed to send Telegram message: {result.get('description', 'Unknown error')}")
            return False
    except Exception as e:
        log("error", f"Error sending Telegram message: {e}")
        return False


def get_gmail_recipient_email() -> Optional[str]:
    """Get the authenticated Gmail user's email address"""
    oauth_path = CredentialManager.get_gmail_oauth_path()
    if not oauth_path:
        return None
    
    try:
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        
        # Load OAuth credentials
        creds = Credentials.from_authorized_user_file(str(oauth_path))
        
        # Refresh token if expired
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        
        # Get user profile to extract email
        service = build("gmail", "v1", credentials=creds)
        profile = service.users().getProfile(userId="me").execute()
        return profile.get("emailAddress")
    except Exception as e:
        log("error", f"Failed to get Gmail email: {e}")
        return None


async def check_sse_server_health(sse_url: str) -> bool:
    """
    Check if the SSE server is up and accessible.
    Returns True if server is healthy, False otherwise.
    """
    try:
        from mcp.client.sse import sse_client
        from mcp import ClientSession
        
        log("info", f"Checking SSE server health at {sse_url}...")
        
        # Try to connect and call health_check tool
        # The sse_client will handle the /messages/ endpoint automatically
        async with sse_client(sse_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                log("info", "SSE server connection established successfully")
                # Try to call health_check tool if available
                try:
                    result = await session.call_tool("health_check", arguments={})
                    log("info", f"SSE server health check: {result}")
                    return True
                except Exception as tool_err:
                    # If health_check doesn't exist, just check if connection works
                    log("info", f"SSE server connected (health_check not available: {tool_err})")
                    return True
    except Exception as e:
        error_msg = str(e)
        if "404" in error_msg or "Not Found" in error_msg:
            log("error", f"SSE server not found at {sse_url}. Make sure the server is running with: python mcp_server_4.py sse")
        else:
            log("error", f"SSE server health check failed: {error_msg}")
        return False


async def ensure_sse_server_ready(profile_config: dict) -> bool:
    """
    Ensure SSE server is ready before proceeding.
    Returns True if SSE server is ready, False otherwise.
    """
    # Find SSE server config
    sse_config = None
    for config in profile_config.get("mcp_servers", []):
        if config.get("transport") == "sse":
            sse_config = config
            break
    
    if not sse_config:
        log("warning", "No SSE server configured, skipping SSE health check")
        return True  # No SSE server means no check needed
    
    sse_url = sse_config.get("url", "http://localhost:8000/sse")
    log("info", f"Verifying SSE server is up at {sse_url}...")
    
    # Try to connect to SSE server
    is_healthy = await check_sse_server_health(sse_url)
    
    if not is_healthy:
        log("error", f"SSE server at {sse_url} is not accessible!")
        log("error", "Please start the SSE server by running:")
        log("error", "  python mcp_server_4.py sse")
        log("error", "Or in a separate terminal, run:")
        log("error", f"  python mcp_server_4.py sse")
        return False
    
    log("info", "✅ SSE server is up and ready")
    return True


async def process_telegram_message(message_text: str, chat_id: str):
    """
    Process a Telegram message through the Agent.
    The agent will store the query/result in Google Sheets and email the link.
    """
    log("info", f"Processing message from chat {chat_id}: {message_text[:50]}...")
    
    # Get recipient email for Gmail
    recipient_email = get_gmail_recipient_email()
    if not recipient_email:
        log("warning", "Could not get Gmail recipient email, will use placeholder")
        recipient_email = "your-email@gmail.com"  # Agent will need to handle this
    
    # Get current timestamp
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Enhance the query to instruct the agent to store in sheets and email
    enhanced_query = f"""User Query: "{message_text}"

Your task:
1. First, process and answer the user query above.
2. Then, store the query and your response in a Google Sheet using write_to_google_sheets tool.
   - Create a row with: Query="{message_text}", Response="<your answer>", Timestamp="{timestamp}"
   - The tool returns a sheet_url
3. Finally, send the Google Sheet link via Gmail using send_gmail tool.
   - to: "{recipient_email}"
   - link: <the sheet_url from step 2>

Complete all three steps: process query → store in sheets → email link."""
    
    try:
        # Load MCP server configs from profiles.yaml
        with open("config/profiles.yaml", "r") as f:
            profile = yaml.safe_load(f)
            mcp_servers = profile.get("mcp_servers", [])
        
        # Ensure SSE server is up before proceeding
        if not await ensure_sse_server_ready(profile):
            error_msg = "❌ SSE server is not accessible. Please start the SSE server before sending messages."
            send_telegram_message(chat_id, error_msg)
            raise Exception("SSE server not available")
        
        multi_mcp = MultiMCP(server_configs=mcp_servers)
        await multi_mcp.initialize()
        
        # Create custom profile with increased max_steps for this workflow
        # (needs to process query + write to sheets + send email)
        custom_profile = AgentProfile()
        custom_profile.max_steps = 6  # Increase from default 3 to allow for all steps
        
        # Create context with custom profile
        context = AgentContext(enhanced_query, profile=custom_profile)
        
        agent = AgentLoop(
            user_input=enhanced_query,
            dispatcher=multi_mcp
        )
        # Override the context with our custom one
        agent.context = context
        
        log("info", "Agent processing query...")
        final_response = await agent.run()
        
        # Extract the final answer
        answer = final_response.replace("FINAL_ANSWER:", "").strip()
        log("info", f"Agent completed: {answer[:100]}...")
        
        # Send confirmation back to Telegram
        confirmation = f"✅ Processed your query. Result stored in Google Sheet and link sent via Gmail to {recipient_email}.\n\nResponse: {answer[:200]}"
        send_telegram_message(chat_id, confirmation)
        
        return answer
        
    except Exception as e:
        log("error", f"Agent processing failed: {e}")
        error_msg = f"❌ Error processing your query: {str(e)}"
        send_telegram_message(chat_id, error_msg)
        raise


async def telegram_bot_loop():
    """
    Main loop that polls Telegram for messages and processes them through the Agent
    """
    log("info", "🤖 Telegram Agent Bot Starting...")
    
    bot_token = get_telegram_bot_token()
    if not bot_token:
        log("error", "Telegram bot token not found. Set TELEGRAM_BOT_TOKEN or create config/telegram_config.json")
        return
    
    # Test bot connection
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getMe"
        response = requests.get(url, timeout=10)
        result = response.json()
        if result.get("ok"):
            bot_info = result.get("result", {})
            log("info", f"Bot connected: @{bot_info.get('username', 'N/A')}")
        else:
            log("error", "Failed to connect to Telegram bot")
            return
    except Exception as e:
        log("error", f"Error connecting to Telegram: {e}")
        return
    
    # Check SSE server before starting message loop
    log("info", "Checking SSE server availability...")
    try:
        with open("config/profiles.yaml", "r") as f:
            profile = yaml.safe_load(f)
        
        if not await ensure_sse_server_ready(profile):
            log("error", "SSE server check failed. Exiting.")
            return
    except Exception as e:
        log("error", f"Failed to check SSE server: {e}")
        log("warning", "Continuing anyway, but SSE server may not be available")
    
    log("info", "📱 Listening for Telegram messages...")
    log("info", "Send a message to your bot to process it through the Agent!")
    
    last_update_id = 0
    processed_updates = set()
    
    while True:
        try:
            updates = get_telegram_updates(offset=last_update_id + 1, limit=10)
            
            for update in updates:
                update_id = update.get("update_id")
                
                # Skip if already processed
                if update_id in processed_updates:
                    continue
                
                processed_updates.add(update_id)
                last_update_id = max(last_update_id, update_id)
                
                # Extract message
                message = update.get("message")
                if not message:
                    continue
                
                message_text = message.get("text", "")
                chat_id = str(message.get("chat", {}).get("id", ""))
                from_user = message.get("from", {})
                username = from_user.get("username", from_user.get("first_name", "Unknown"))
                
                if not message_text:
                    continue
                
                log("info", f"📨 New message from @{username} (chat_id: {chat_id}): {message_text}")
                
                # Send acknowledgment
                send_telegram_message(chat_id, "🔄 Processing your query through the Agent...")
                
                # Process message through agent
                try:
                    await process_telegram_message(message_text, chat_id)
                except Exception as e:
                    log("error", f"Failed to process message: {e}")
                    send_telegram_message(chat_id, f"❌ Error: {str(e)}")
            
            # Wait before next poll
            await asyncio.sleep(2)
            
        except KeyboardInterrupt:
            log("info", "Shutting down...")
            break
        except Exception as e:
            log("error", f"Error in bot loop: {e}")
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(telegram_bot_loop())

