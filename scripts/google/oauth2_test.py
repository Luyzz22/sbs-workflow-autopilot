from google_auth_oauthlib.flow import InstalledAppFlow

# Erstelle den Flow für OAuth2
flow = InstalledAppFlow.from_client_secrets_file(
    'client_secret.json',
    scopes=['https://www.googleapis.com/auth/gmail.readonly', 'https://www.googleapis.com/auth/gmail.send']
)

flow.redirect_uri = 'http://localhost:8080/callback'  # Setze die Weiterleitungs-URL

creds = flow.run_local_server(port=8080)  # Starte den lokalen Server

