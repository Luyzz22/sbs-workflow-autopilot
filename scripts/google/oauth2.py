import os
import pickle
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

# Die Scopes, die für den Zugriff auf Gmail benötigt werden
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly', 
          'https://www.googleapis.com/auth/gmail.send']

# Pfad zur heruntergeladenen Client-ID-Datei (von der Google Cloud Console)
CLIENT_SECRET_FILE = 'client_secret.json'

def authenticate_gmail():
    """Funktion zur Authentifizierung mit Gmail über OAuth 2.0."""
    creds = None
    # Die Datei token.pickle speichert das Zugangstoken des Nutzers
    # und speichert es, um in zukünftigen Programmläufen wieder verwendet zu werden.
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)

    # Wenn keine gültigen Anmeldeinformationen vorhanden sind, lasse den Benutzer einloggen
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                CLIENT_SECRET_FILE, SCOPES)
            creds = flow.run_local_server(port=8080)
        
        # Speichere das Zugangstoken für zukünftige Verwendung
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)

    # Erstelle einen Gmail API-Client
    service = build('gmail', 'v1', credentials=creds)
    return service

if __name__ == '__main__':
    service = authenticate_gmail()
    print("Gmail Authentifizierung erfolgreich!")

