# 🎵 VibeFM

A full-stack web application that connects to Spotify to help users explore their listening habits and discover music.

![Python](https://img.shields.io/badge/Python-3.x-blue)
![Flask](https://img.shields.io/badge/Flask-3.0.3-lightgrey)
![Spotipy](https://img.shields.io/badge/Spotipy-2.24.0-green)
![Deployed on](https://img.shields.io/badge/Deployed%20on-Vercel-black)

---

## 📖 Overview

VibeFM lets Spotify users:

- **View Top Tracks** — See your 50 most-listened-to tracks across three time windows (4 weeks, 6 months, 1 year).
- **View Top Artists** — Discover your 50 most-listened-to artists across the same time ranges.
- **Listening Trends** — Compare track and artist rankings across time ranges, see ranking overlap, and chart recent plays.
- **Discover Music** — Swipe through recommendations based on selected or randomly chosen Spotify tracks.

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3, Flask |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript |
| **Spotify Integration** | [Spotipy](https://spotipy.readthedocs.io/) (Python wrapper for the Spotify Web API) |
| **Authentication** | OAuth 2.0 Authorization Code Flow via Spotify |
| **Deployment** | Vercel (Serverless Python) |
| **Environment Management** | python-dotenv |

## 🏗 Architecture

```
VibeFM/
├── mainVibeFM.py            # Flask application entry point & route definitions
├── user_authentication.py   # Spotify OAuth 2.0 flow (auth URL, token exchange, cache)
├── user_stats.py            # Fetches top tracks and top artists from Spotify API
├── spotify_utils.py         # Utility functions (playlist lookup, song search)
├── templates/               # Jinja2 HTML templates
│   ├── index.html           # Landing / login page
│   ├── dashboard.html       # Main dashboard
│   ├── top_tracks.html      # Top tracks view
│   ├── top_artists.html     # Top artists view
│   ├── listening_trends.html # Ranking and recent-listening charts
│   └── discover.html        # Swipe-based music discovery
├── static/
│   ├── styles/              # Page styles, including discover and trends styles
│   └── scripts/             # Client-side JS for discovery, trends, and listening stats
├── requirements.txt
├── vercel.json              # Vercel deployment configuration
└── .env                     # Environment variables (not committed)
```

## 🔐 Spotify API Integration

### Authentication

VibeFM uses the **OAuth 2.0 Authorization Code Flow**:

1. The user clicks "Log in with Spotify" and is redirected to Spotify's authorization page with a random, session-bound state value.
2. After granting permissions, Spotify redirects back with the authorization code and state value.
3. The server validates the state before exchanging the authorization code.
4. The server exchanges the code for an access token and refresh token.
5. Tokens are stored in a per-session server-side Spotipy cache. The signed Flask session contains only the cache identifier and non-secret session data.

Session-specific cache files (stored in `/tmp`) ensure that concurrent users don't share token state. Spotipy's OAuth manager refreshes expired access tokens using the cached refresh token.

### Scopes Requested

| Scope | Purpose |
|---|---|
| `user-top-read` | Retrieve top tracks and artists |
| `user-library-read` | Use saved songs as Discovery seeds |
| `user-library-modify` | Add discovered tracks to saved songs |
| `playlist-read-private` | List user's private playlists |
| `playlist-modify-public` / `playlist-modify-private` | Add discovered tracks to a playlist |
| `user-read-recently-played` | Show recent plays in Listening Trends |

## ⚠️ Known API Deprecations & Limitations

### Spotify API Deprecations

- **Audio Features & Audio Analysis endpoints** — Spotify deprecated these endpoints (November 2024). VibeFM does not currently rely on them; future features requiring track-level audio attributes (tempo, energy, danceability, etc.) would need another data source.

### Current Limitations

- **Artist-based recommendations.** Discovery uses Deezer artist radio, so recommendations are based on each seed artist rather than individual tracks.
- **Recent listening is limited to Spotify's currently available recent-play history.** Trend charts are computed on demand and are not a persistent listening timeline.
- **Ephemeral token cache.** The server-side Spotipy cache lives in `/tmp`; a cold serverless instance may require the user to authenticate again.
- **No pagination beyond 50 for top tracks/artists.** The Spotify API caps `current_user_top_tracks` and `current_user_top_artists` at 50 items, which is the current hard limit.

## 🎨 Design Decisions

- **Vanilla JavaScript over a frontend framework.** The application's UI is relatively straightforward (tab switching, form submission, dynamic list rendering). Using vanilla JS keeps the bundle size at zero and avoids build-step complexity, which is appropriate for the project's scope.
- **Server-rendered templates with AJAX data loading.** Page shells are rendered via Jinja2 on the server, while dynamic content (tracks, artists, playlists) is fetched asynchronously via `fetch()` calls to JSON API endpoints. This provides a responsive feel without the overhead of a full SPA.
- **Modular Python backend.** Spotify authentication, listening statistics, and discovery logic live in focused modules, keeping `mainVibeFM.py` as the routing layer.
- **Spotify-inspired UI.** The dark theme, green accent color (#1db954), and card-based layout intentionally mirror Spotify's visual language to create a familiar experience for users.
- **Vercel deployment.** Chosen for zero-config Python serverless hosting with automatic HTTPS and global CDN for static assets.

## 🚀 Getting Started

### Prerequisites

- Python 3.x
- A [Spotify Developer](https://developer.spotify.com/dashboard) application (Client ID, Client Secret, Redirect URI)

### Setup

```bash
# Clone the repository
git clone https://github.com/<your-username>/VibeFM.git
cd VibeFM

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create a .env file with your Spotify credentials
cat <<EOF > .env
CLIENT_ID=your_client_id
CLIENT_SECRET=your_client_secret
REDIRECT_URI=http://localhost:5000/callback
SECRET_KEY=$(python -c "import os; print(os.urandom(24).hex())")
EOF

# Run the development server
python mainVibeFM.py
```

Navigate to `http://localhost:5000` and log in with your Spotify account.

For Vercel, configure `CLIENT_ID`, `CLIENT_SECRET`, `REDIRECT_URI`, and a strong, unique `SECRET_KEY` in the project's environment settings. The application refuses to start without `SECRET_KEY`; do not put that secret in `vercel.json` or commit it to source control.

## 📄 License

This project is for educational and portfolio purposes.
