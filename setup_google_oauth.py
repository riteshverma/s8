#!/usr/bin/env python3
"""
Setup script to get Google OAuth credentials with all required scopes.
Run this script to generate gmail_oauth.json with Gmail, Sheets, and Drive scopes.
"""

import os
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

# Scopes needed for Gmail, Sheets, and Drive
SCOPES = [
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

def main():
    # Get credentials file path
    creds_file = Path("client_secret.json")
    if not creds_file.exists():
        creds_file = Path("config/client_secret.json")
    
    if not creds_file.exists():
        print("ERROR: credentials.json not found!")
        print("Please download it from Google Cloud Console:")
        print("1. Go to https://console.cloud.google.com/")
        print("2. Create a project or select existing one")
        print("3. Enable Gmail API, Google Sheets API, and Google Drive API")
        print("4. Create OAuth 2.0 credentials (Desktop app)")
        print("5. Download credentials.json to project root or config/ directory")
        return
    
    # Create OAuth flow
    flow = InstalledAppFlow.from_client_secrets_file(
        str(creds_file),
        SCOPES
    )
    
    # Run the flow to get credentials
    creds = flow.run_local_server(port=0)
    
    # Save credentials
    output_file = Path("gmail_oauth.json")
    if not output_file.exists():
        output_file = Path("config/gmail_oauth.json")
    
    # Convert to dict and save
    creds_dict = {
        'token': creds.token,
        'refresh_token': creds.refresh_token,
        'token_uri': creds.token_uri,
        'client_id': creds.client_id,
        'client_secret': creds.client_secret,
        'scopes': creds.scopes,
        'universe_domain': getattr(creds, 'universe_domain', 'googleapis.com'),
        'account': getattr(creds, 'account', ''),
        'expiry': creds.expiry.isoformat() if creds.expiry else None
    }
    
    with open(output_file, 'w') as f:
        json.dump(creds_dict, f, indent=2)
    
    print(f"\n✅ Success! Credentials saved to: {output_file}")
    print(f"Scopes granted: {creds.scopes}")
    print("\nYou can now use Gmail, Google Sheets, and Google Drive tools!")

if __name__ == "__main__":
    main()

