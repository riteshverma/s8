from mcp.server.fastmcp import FastMCP, Image
from mcp.server.fastmcp.prompts import base
from mcp.types import TextContent
from mcp import types
from PIL import Image as PILImage
import math
import sys
import os
import json
import faiss
import numpy as np
from pathlib import Path
import requests
from markitdown import MarkItDown
import time
from models import (
    AddInput, AddOutput, SqrtInput, SqrtOutput, 
    StringsToIntsInput, StringsToIntsOutput, 
    ExpSumInput, ExpSumOutput, ShellCommandInput,
    TelegramSendMessageInput, TelegramSendMessageOutput,
    TelegramGetUpdatesInput, TelegramGetUpdatesOutput,
    TelegramGetChatInput, TelegramGetChatOutput,
    SheetsWriteInput, SheetsWriteOutput,
    GmailSendInput, GmailSendOutput
)
from modules.credentials import CredentialManager
from tqdm import tqdm
import hashlib
from pydantic import BaseModel
import subprocess
import sqlite3
from io import StringIO
from typing import Optional


class PythonCodeInput(BaseModel):
    code: str


class PythonCodeOutput(BaseModel):
    result: str


# Helper function to log to stderr (doesn't interfere with JSON-RPC on stdout)
def debug_log(message: str):
    """Log debug messages to stderr to avoid interfering with JSON-RPC on stdout"""
    sys.stderr.write(f"{message}\n")
    sys.stderr.flush()


mcp = FastMCP("Calculator")


@mcp.tool()
def add(input: AddInput) -> AddOutput:
    """Add two numbers. Usage: add|input={"a": 10, "b": 5}"""
    debug_log("CALLED: add(AddInput) -> AddOutput")
    return AddOutput(result=input.a + input.b)

@mcp.tool()
def sqrt(input: SqrtInput) -> SqrtOutput:
    """Compute the square root of a number. Usage: sqrt|input={"a": 49}"""
    debug_log("CALLED: sqrt(SqrtInput) -> SqrtOutput")
    return SqrtOutput(result=input.a ** 0.5)

# subtraction tool
@mcp.tool()
def subtract(a: int, b: int) -> int:
    """Subtract one number from another. Usage: subtract|a=10|b=3"""
    debug_log("CALLED: subtract(a: int, b: int) -> int:")
    return int(a - b)

# multiplication tool
@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two integers. Usage: multiply|a=6|b=7"""
    debug_log("CALLED: multiply(a: int, b: int) -> int:")
    return int(a * b)

#  division tool
@mcp.tool() 
def divide(a: int, b: int) -> float:
    """Divide one number by another. Usage: divide|a=20|b=4"""
    debug_log("CALLED: divide(a: int, b: int) -> float:")
    return float(a / b)

# power tool
@mcp.tool()
def power(a: int, b: int) -> int:
    """Compute a raised to the power of b. Usage: power|a=2|b=10"""
    debug_log("CALLED: power(a: int, b: int) -> int:")
    return int(a ** b)


# cube root tool
@mcp.tool()
def cbrt(a: int) -> float:
    """Compute the cube root of a number. Usage: cbrt|a=27"""
    debug_log("CALLED: cbrt(a: int) -> float:")
    return float(a ** (1/3))

# factorial tool
@mcp.tool()
def factorial(a: int) -> int:
    """Compute the factorial of a number. Usage: factorial|a=5"""
    debug_log("CALLED: factorial(a: int) -> int:")
    return int(math.factorial(a))

# remainder tool
@mcp.tool()
def remainder(a: int, b: int) -> int:
    """Compute the remainder of a divided by b. Usage: remainder|a=17|b=4"""
    debug_log("CALLED: remainder(a: int, b: int) -> int:")
    return int(a % b)

# sin tool
@mcp.tool()
def sin(a: int) -> float:
    """Compute sine of an angle in radians. Usage: sin|a=1"""
    debug_log("CALLED: sin(a: int) -> float:")
    return float(math.sin(a))

# cos tool
@mcp.tool()
def cos(a: int) -> float:
    """Compute cosine of an angle in radians. Usage: cos|a=1"""
    debug_log("CALLED: cos(a: int) -> float:")
    return float(math.cos(a))

# tan tool
@mcp.tool()
def tan(a: int) -> float:
    """Compute tangent of an angle in radians. Usage: tan|a=1"""
    debug_log("CALLED: tan(a: int) -> float:")
    return float(math.tan(a))

# mine tool
@mcp.tool()
def mine(a: int, b: int) -> int:
    """special mining tool"""
    debug_log("CALLED: mine(a: int, b: int) -> int:")
    return int(a - b - b)

@mcp.tool()
def create_thumbnail(image_path: str) -> Image:
    """Create a 100x100 thumbnail from image. Usage: create_thumbnail|image_path="example.jpg\""""
    debug_log("CALLED: create_thumbnail(image_path: str) -> Image:")
    img = PILImage.open(image_path)
    img.thumbnail((100, 100))
    return Image(data=img.tobytes(), format="png")

@mcp.tool()
def strings_to_chars_to_int(input: StringsToIntsInput) -> StringsToIntsOutput:
    """Convert characters to ASCII values. Usage: strings_to_chars_to_int|input={"string": "INDIA"}"""
    debug_log("CALLED: strings_to_chars_to_int(StringsToIntsInput) -> StringsToIntsOutput")
    ascii_values = [ord(char) for char in input.string]
    return StringsToIntsOutput(ascii_values=ascii_values)

@mcp.tool()
def int_list_to_exponential_sum(input: ExpSumInput) -> ExpSumOutput:
    """Sum exponentials of int list. Usage: int_list_to_exponential_sum|input={"numbers": [65, 66, 67]}"""
    debug_log("CALLED: int_list_to_exponential_sum(ExpSumInput) -> ExpSumOutput")
    result = sum(math.exp(i) for i in input.int_list)
    return ExpSumOutput(result=result)

@mcp.tool()
def fibonacci_numbers(n: int) -> list:
    """Generate first n Fibonacci numbers. Usage: fibonacci_numbers|n=10"""
    debug_log("CALLED: fibonacci_numbers(n: int) -> list:")
    if n <= 0:
        return []
    fib_sequence = [0, 1]
    for _ in range(2, n):
        fib_sequence.append(fib_sequence[-1] + fib_sequence[-2])
    return fib_sequence[:n]

@mcp.tool()
def run_python_sandbox(input: PythonCodeInput) -> PythonCodeOutput:
    """Run math code in Python sandbox. Usage: run_python_sandbox|input={"code": "result = math.sqrt(49)"}"""
    import io

    allowed_globals = {
        "__builtins__": __builtins__
    }

    local_vars = {}

    # Capture print output
    stdout_backup = sys.stdout
    output_buffer = io.StringIO()
    sys.stdout = output_buffer

    try:
        exec(input.code, allowed_globals, local_vars)
        sys.stdout = stdout_backup
        result = local_vars.get("result", output_buffer.getvalue().strip() or "Executed.")
        return PythonCodeOutput(result=str(result))
    except Exception as e:
        sys.stdout = stdout_backup
        return PythonCodeOutput(result=f"ERROR: {e}")


@mcp.tool()
def run_shell_command(input: ShellCommandInput) -> PythonCodeOutput:
    """Run a safe shell command. Usage: run_shell_command|input={"command": "ls"}"""
    allowed_commands = ["ls", "cat", "pwd", "df", "whoami"]

    tokens = input.command.strip().split()
    if tokens[0] not in allowed_commands:
        return PythonCodeOutput(result="Command not allowed.")

    try:
        result = subprocess.run(
            input.command, shell=True,
            capture_output=True, timeout=3
        )
        output = result.stdout.decode() or result.stderr.decode()
        return PythonCodeOutput(result=output.strip())
    except Exception as e:
        return PythonCodeOutput(result=f"ERROR: {e}")


@mcp.tool()
def run_sql_query(input: PythonCodeInput) -> PythonCodeOutput:
    """Run safe SELECT-only SQL query. Usage: run_sql_query|input={"code": "SELECT * FROM users LIMIT 5"}"""
    if not input.code.strip().lower().startswith("select"):
        return PythonCodeOutput(result="Only SELECT queries allowed.")

    try:
        conn = sqlite3.connect("example.db")
        cursor = conn.cursor()
        cursor.execute(input.code)
        rows = cursor.fetchall()
        result = "\n".join(str(row) for row in rows)
        return PythonCodeOutput(result=result or "No results.")
    except Exception as e:
        return PythonCodeOutput(result=f"ERROR: {e}")


# ===== F1 Standings Tool =====
@mcp.tool()
def formula1(command: str) -> PythonCodeOutput:
    """F1 Formula 1 racing tool. Commands: get_standings. Usage: formula1|command=get_standings"""
    debug_log(f"CALLED: formula1(command: {command}) -> PythonCodeOutput")
    
    if command == "get_standings":
        try:
            url = "https://api.jolpi.ca/ergast/f1/2025/driverstandings/?format=json"
            data = requests.get(url, timeout=10).json()
            
            standings = []
            drivers = (
                data["MRData"]
                ["StandingsTable"]
                ["StandingsLists"][0]
                ["DriverStandings"]
            )
            
            for d in drivers:
                standings.append({
                    "position": int(d["position"]),
                    "driver": f"{d['Driver']['givenName']} {d['Driver']['familyName']}",
                    "points": int(d["points"])
                })
            
            result_text = "\n".join([
                f"{s['position']}. {s['driver']}: {s['points']} points"
                for s in standings
            ])
            return PythonCodeOutput(result=result_text)
        except Exception as e:
            return PythonCodeOutput(result=f"ERROR: {str(e)}")
    else:
        return PythonCodeOutput(result=f"Unknown command: {command}. Available: get_standings")

@mcp.tool()
def get_f1_standings_rows() -> PythonCodeOutput:
    """Get 2025 F1 standings as structured rows for CSV export.
    
    Returns JSON array of standings with Position, Driver, and Points.
    Usage: get_f1_standings_rows
    """
    debug_log("CALLED: get_f1_standings_rows() -> PythonCodeOutput")
    
    try:
        url = "https://api.jolpi.ca/ergast/f1/2025/driverstandings/?format=json"
        data = requests.get(url, timeout=10).json()
        
        rows = []
        drivers = (
            data["MRData"]
            ["StandingsTable"]
            ["StandingsLists"][0]
            ["DriverStandings"]
        )
        
        for d in drivers:
            rows.append({
                "Position": int(d["position"]),
                "Driver": f"{d['Driver']['givenName']} {d['Driver']['familyName']}",
                "Points": int(d["points"])
            })
        
        return PythonCodeOutput(result=json.dumps(rows, indent=2))
    except Exception as e:
        return PythonCodeOutput(result=f"ERROR: {str(e)}")


# ===== Telegram Tools =====

def get_telegram_bot_token() -> Optional[str]:
    """Get Telegram bot token using credential manager"""
    return CredentialManager.get_telegram_token()

@mcp.tool()
def send_telegram_message(input: TelegramSendMessageInput) -> TelegramSendMessageOutput:
    """Send a message via Telegram bot. 
    
    To get a valid chat_id:
    1. Start a chat with your bot on Telegram
    2. Send a message to the bot
    3. Use get_telegram_updates to retrieve the chat_id from the updates
    
    Usage: send_telegram_message|input={"chat_id": "123456789", "message": "Hello!"}
    Note: chat_id can be a user ID (numeric string) or username (e.g., "@username")
    """
    debug_log("CALLED: send_telegram_message(TelegramSendMessageInput) -> TelegramSendMessageOutput")
    
    bot_token = get_telegram_bot_token()
    if not bot_token:
        return TelegramSendMessageOutput(
            success=False,
            error="Telegram bot token not found. Set TELEGRAM_BOT_TOKEN environment variable or create telegram_config.json"
        )
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": input.chat_id,
            "text": input.message,
            "parse_mode": input.parse_mode
        }
        
        response = requests.post(url, json=payload, timeout=10)
        result = response.json()
        
        if result.get("ok"):
            return TelegramSendMessageOutput(
                success=True,
                message_id=result.get("result", {}).get("message_id")
            )
        else:
            # Extract Telegram's error description
            error_desc = result.get("description", "Unknown error")
            error_code = result.get("error_code", "")
            return TelegramSendMessageOutput(
                success=False,
                error=f"Telegram API error ({error_code}): {error_desc}. Common causes: invalid chat_id, bot not started by user, or chat not accessible."
            )
    except requests.exceptions.HTTPError as e:
        # Try to get error details from response
        try:
            result = e.response.json()
            error_desc = result.get("description", str(e))
            error_code = result.get("error_code", "")
            return TelegramSendMessageOutput(
                success=False,
                error=f"Telegram API HTTP error ({error_code}): {error_desc}"
            )
        except:
            return TelegramSendMessageOutput(
                success=False,
                error=f"HTTP error: {str(e)}"
            )
    except Exception as e:
        return TelegramSendMessageOutput(
            success=False,
            error=f"ERROR: {str(e)}"
        )

@mcp.tool()
def get_telegram_updates(input: TelegramGetUpdatesInput) -> TelegramGetUpdatesOutput:
    """Get updates (messages) from Telegram bot. 
    
    Use this to get chat_id for sending messages. The chat_id is in updates[].message.chat.id
    Usage: get_telegram_updates|input={"offset": 0, "limit": 10}
    """
    debug_log("CALLED: get_telegram_updates(TelegramGetUpdatesInput) -> TelegramGetUpdatesOutput")
    
    bot_token = get_telegram_bot_token()
    if not bot_token:
        return TelegramGetUpdatesOutput(updates=[], success=False)
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getUpdates"
        params = {
            "offset": input.offset,
            "limit": input.limit,
            "timeout": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        if result.get("ok"):
            return TelegramGetUpdatesOutput(
                updates=result.get("result", []),
                success=True
            )
        else:
            return TelegramGetUpdatesOutput(
                updates=[],
                success=False
            )
    except Exception as e:
        return TelegramGetUpdatesOutput(
            updates=[],
            success=False
        )

@mcp.tool()
def get_telegram_chat_info(input: TelegramGetChatInput) -> TelegramGetChatOutput:
    """Get information about a Telegram chat. Usage: get_telegram_chat_info|input={"chat_id": "123456789"}"""
    debug_log("CALLED: get_telegram_chat_info(TelegramGetChatInput) -> TelegramGetChatOutput")
    
    bot_token = get_telegram_bot_token()
    if not bot_token:
        return TelegramGetChatOutput(
            chat_info={},
            success=False,
            error="Telegram bot token not found"
        )
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getChat"
        params = {"chat_id": input.chat_id}
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        if result.get("ok"):
            return TelegramGetChatOutput(
                chat_info=result.get("result", {}),
                success=True
            )
        else:
            return TelegramGetChatOutput(
                chat_info={},
                success=False,
                error=result.get("description", "Unknown error")
            )
    except Exception as e:
        return TelegramGetChatOutput(
            chat_info={},
            success=False,
            error=f"ERROR: {str(e)}"
        )

@mcp.tool()
def get_telegram_bot_info() -> PythonCodeOutput:
    """Get information about the Telegram bot. Usage: get_telegram_bot_info"""
    debug_log("CALLED: get_telegram_bot_info() -> PythonCodeOutput")
    
    bot_token = get_telegram_bot_token()
    if not bot_token:
        return PythonCodeOutput(result="ERROR: Telegram bot token not found")
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getMe"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        if result.get("ok"):
            bot_info = result.get("result", {})
            return PythonCodeOutput(
                result=json.dumps(bot_info, indent=2)
            )
        else:
            return PythonCodeOutput(result=f"ERROR: {result.get('description', 'Unknown error')}")
    except Exception as e:
        return PythonCodeOutput(result=f"ERROR: {str(e)}")


# ===== Google Sheets Tool =====

@mcp.tool()
def write_to_google_sheets(input: SheetsWriteInput) -> SheetsWriteOutput:
    """Create a Google Sheet with data and return a shareable link.
    
    Creates an actual Google Sheet using Google Sheets API and returns a shareable link.
    Usage: write_to_google_sheets|input={"rows": [{"Position": 1, "Driver": "Max Verstappen", "Points": 100}]}
    
    Requires Google Sheets OAuth credentials:
    - Place google_sheets_oauth.json in project root or config/ directory
    - Or use gmail_oauth.json (same OAuth can work for both)
    """
    debug_log("CALLED: write_to_google_sheets(SheetsWriteInput) -> SheetsWriteOutput")
    
    try:
        if not input.rows:
            return SheetsWriteOutput(
                success=False,
                sheet_url=""
            )
        
        # Get OAuth credentials
        oauth_path = CredentialManager.get_google_sheets_oauth_path()
        if not oauth_path:
            return SheetsWriteOutput(
                success=False,
                sheet_url="ERROR: Google Sheets OAuth credentials not found. Place google_sheets_oauth.json or gmail_oauth.json in project root or config/ directory."
            )
        
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        
        # Required scopes for Google Sheets and Drive
        REQUIRED_SCOPES = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        
        # Load OAuth credentials
        creds = Credentials.from_authorized_user_file(str(oauth_path))
        
        # Check if we have the required scopes
        if not creds.scopes or not all(scope in creds.scopes for scope in REQUIRED_SCOPES):
            # Try to refresh with new scopes
            if creds.expired and creds.refresh_token:
                try:
                    # Request new scopes
                    creds.refresh(Request())
                    # If still missing scopes, we need to re-authorize
                    if not all(scope in creds.scopes for scope in REQUIRED_SCOPES):
                        return SheetsWriteOutput(
                            success=False,
                            sheet_url="ERROR: OAuth token missing required scopes for Google Sheets and Drive. Run 'python setup_google_oauth.py' to re-authorize with all required scopes, or delete gmail_oauth.json and re-run the OAuth flow with scopes: https://www.googleapis.com/auth/spreadsheets and https://www.googleapis.com/auth/drive"
                        )
                except Exception as e:
                    return SheetsWriteOutput(
                        success=False,
                        sheet_url=f"ERROR: Failed to refresh credentials. Please re-authorize. Error: {str(e)}"
                    )
            else:
                return SheetsWriteOutput(
                    success=False,
                    sheet_url="ERROR: OAuth token missing required scopes for Google Sheets. Current scopes: " + str(creds.scopes) + ". Run 'python setup_google_oauth.py' to re-authorize with all required scopes (Gmail, Sheets, Drive)."
                )
        
        # Refresh token if expired
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        
        sheets_service = build("sheets", "v4", credentials=creds)
        drive_service = build("drive", "v3", credentials=creds)
        
        # Get all unique keys from all rows to create headers
        all_keys = set()
        for row in input.rows:
            all_keys.update(row.keys())
        headers = sorted(all_keys)
        
        # Prepare data for Google Sheets
        values = [headers]  # Header row
        for row in input.rows:
            values.append([str(row.get(key, "")) for key in headers])
        
        # Create a new spreadsheet
        spreadsheet = {
            'properties': {
                'title': f'F1 Standings {time.strftime("%Y-%m-%d %H:%M:%S")}'
            }
        }
        spreadsheet = sheets_service.spreadsheets().create(body=spreadsheet).execute()
        spreadsheet_id = spreadsheet.get('spreadsheetId')
        
        # Write data to the sheet
        range_name = 'Sheet1!A1'
        body = {
            'values': values
        }
        sheets_service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueInputOption='RAW',
            body=body
        ).execute()
        
        # Format header row (bold)
        requests = [{
            'repeatCell': {
                'range': {
                    'sheetId': 0,
                    'startRowIndex': 0,
                    'endRowIndex': 1
                },
                'cell': {
                    'userEnteredFormat': {
                        'textFormat': {
                            'bold': True
                        }
                    }
                },
                'fields': 'userEnteredFormat.textFormat.bold'
            }
        }]
        sheets_service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={'requests': requests}
        ).execute()
        
        # Make the sheet publicly viewable (optional - you can remove this if you want it private)
        permission = {
            'type': 'anyone',
            'role': 'reader'
        }
        drive_service.permissions().create(
            fileId=spreadsheet_id,
            body=permission
        ).execute()
        
        # Get shareable link
        sheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"
        
        return SheetsWriteOutput(
            success=True,
            sheet_url=sheet_url
        )
    except ImportError as e:
        return SheetsWriteOutput(
            success=False,
            sheet_url=f"ERROR: Missing required package: {str(e)}. Install with: pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
        )
    except Exception as e:
        debug_log(f"Error writing to Google Sheets: {e}")
        return SheetsWriteOutput(
            success=False,
            sheet_url=f"ERROR: {str(e)}"
        )


# ===== Gmail Tool =====

def get_gmail_oauth_path() -> Optional[Path]:
    """Get path to Gmail OAuth credentials file using credential manager"""
    return CredentialManager.get_gmail_oauth_path()

@mcp.tool()
def send_gmail(input: GmailSendInput) -> GmailSendOutput:
    """Send an email via Gmail API with a file attachment or link.
    
    The 'link' parameter can be:
    - A file path to attach (e.g., "/path/to/file.csv")
    - A Google Sheet URL (e.g., "https://docs.google.com/spreadsheets/d/...")
    - Any other URL/link
    
    Usage: send_gmail|input={"to": "recipient@example.com", "link": "https://docs.google.com/spreadsheets/d/..."}
    
    Requires Gmail OAuth credentials:
    - Place gmail_oauth.json in the project root or config/ directory
    - To get OAuth credentials, follow: https://developers.google.com/gmail/api/quickstart/python
    """
    debug_log("CALLED: send_gmail(GmailSendInput) -> GmailSendOutput")
    
    oauth_path = get_gmail_oauth_path()
    if not oauth_path:
        return GmailSendOutput(
            success=False,
            message="Gmail OAuth credentials not found. Place gmail_oauth.json in project root or config/ directory. See: https://developers.google.com/gmail/api/quickstart/python"
        )
    
    try:
        from email.message import EmailMessage
        import base64
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        
        # Load OAuth credentials
        creds = Credentials.from_authorized_user_file(str(oauth_path))
        service = build("gmail", "v1", credentials=creds)
        
        # Check if link is a file path or a URL
        file_path = Path(input.link)
        has_attachment = file_path.exists() and file_path.is_file()
        is_google_sheet = "docs.google.com" in input.link or "spreadsheets" in input.link
        
        # Create email message
        msg = EmailMessage()
        msg["To"] = input.to
        msg["From"] = "me"
        
        if has_attachment:
            # Attach the file
            msg["Subject"] = "F1 Standings CSV File"
            with open(file_path, "rb") as f:
                file_data = f.read()
                msg.add_attachment(
                    file_data,
                    maintype="text",
                    subtype="csv",
                    filename=file_path.name
                )
            msg.set_content(f"Please find attached the F1 standings CSV file: {file_path.name}")
        elif is_google_sheet:
            # Send Google Sheet link
            msg["Subject"] = "F1 Current Standings Sheet"
            msg.set_content(f"Here is the Google Sheet with F1 standings:\n\n{input.link}\n\nYou can view and edit the sheet using the link above.")
        else:
            # Generic link
            msg["Subject"] = "F1 Current Standings Sheet"
            msg.set_content(f"Here is the link:\n{input.link}")
        
        # Encode and send
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        result = service.users().messages().send(
            userId="me",
            body={"raw": raw}
        ).execute()
        
        attachment_info = f" with attachment: {file_path.name}" if has_attachment else ""
        return GmailSendOutput(
            success=True,
            message=f"Email sent successfully to {input.to}{attachment_info}. Message ID: {result.get('id', 'N/A')}"
        )
    except ImportError as e:
        return GmailSendOutput(
            success=False,
            message=f"Missing required package: {str(e)}. Install with: pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
        )
    except Exception as e:
        debug_log(f"Error sending email: {e}")
        return GmailSendOutput(
            success=False,
            message=f"ERROR: {str(e)}"
        )


# DEFINE RESOURCES

@mcp.resource("greeting://{name}")
def get_greeting(name: str) -> str:
    """Get a personalized greeting"""
    debug_log("CALLED: get_greeting(name: str) -> str:")
    return f"Hello, {name}!"


# DEFINE AVAILABLE PROMPTS
@mcp.prompt()
def review_code(code: str) -> str:
    return f"Please review this code:\n\n{code}"


@mcp.prompt()
def debug_error(error: str) -> list[base.Message]:
    return [
        base.UserMessage("I'm seeing this error:"),
        base.UserMessage(error),
        base.AssistantMessage("I'll help debug that. What have you tried so far?"),
    ]


if __name__ == "__main__":
    debug_log("mcp_server_1.py starting")
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="stdio")
        debug_log("\nShutting down...")
