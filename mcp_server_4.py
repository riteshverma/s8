# mcp_server_4.py → SSE Server for Gmail, Telegram, and Google Sheets
# This server supports Server-Sent Events (SSE) transport

from mcp.server.fastmcp import FastMCP
import sys
import os
from pathlib import Path
from typing import Optional
import json

# Import credential manager
from modules.credentials import CredentialManager

# Helper function to log to stderr
def debug_log(message: str):
    """Log debug messages to stderr to avoid interfering with JSON-RPC on stdout"""
    sys.stderr.write(f"[mcp_server_4] {message}\n")
    sys.stderr.flush()

# Create FastMCP instance
mcp = FastMCP("Gmail-Telegram-Sheets-SSE")

@mcp.tool()
def get_credentials_status() -> dict:
    """Check status of all credentials (Gmail, Telegram, Google Sheets).
    
    Returns a dictionary showing which credentials are available.
    Usage: get_credentials_status
    """
    debug_log("CALLED: get_credentials_status()")
    
    status = {
        "telegram": CredentialManager.get_telegram_token() is not None,
        "gmail": CredentialManager.get_gmail_oauth_path() is not None,
        "google_sheets": CredentialManager.get_google_sheets_oauth_path() is not None,
        "google_credentials": CredentialManager.get_google_credentials_file() is not None
    }
    
    return status

@mcp.tool()
def health_check() -> dict:
    """Health check endpoint for SSE server.
    
    Usage: health_check
    """
    debug_log("CALLED: health_check()")
    return {
        "status": "healthy",
        "server": "mcp_server_4",
        "transport": "sse"
    }

if __name__ == "__main__":
    import sys
    
    # Check if SSE transport is requested
    if len(sys.argv) > 1 and sys.argv[1] == "sse":
        debug_log("mcp_server_4.py starting with SSE transport")
        # Explicitly set both paths to be under /sse
        mcp.settings.sse_path = "/sse"
        mcp.settings.message_path = "/sse/messages/"
        debug_log("SSE endpoint: http://localhost:8000/sse (GET)")
        debug_log("Messages endpoint: http://localhost:8000/sse/messages/ (POST)")
        debug_log("Client should connect to: http://localhost:8000/sse")
        # Run with SSE transport
        # Both paths are explicitly set, so mount_path doesn't matter
        try:
            mcp.run(transport="sse", mount_path=None)
        except KeyboardInterrupt:
            debug_log("SSE server stopped by user")
        except Exception as e:
            debug_log(f"Error running SSE server: {e}")
            raise
    else:
        debug_log("mcp_server_4.py starting with stdio transport")
        debug_log("To run with SSE: python mcp_server_4.py sse")
        mcp.run(transport="stdio")
    
    debug_log("mcp_server_4.py shutting down")

