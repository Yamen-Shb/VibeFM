import hmac
import json
import os
import secrets
from dotenv import load_dotenv
import spotipy
from flask import Flask, render_template, request, redirect, session, jsonify, Response
import user_authentication
import user_stats
import swipe_discovery

load_dotenv()

app = Flask(__name__)
secret_key = os.environ.get('SECRET_KEY')
if not secret_key or len(secret_key) < 32:
    raise RuntimeError("SECRET_KEY must be configured with at least 32 characters.")

app.secret_key = secret_key
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=(
        os.environ.get('FLASK_ENV') == 'production'
        or os.environ.get('VERCEL') == '1'
    ),
)


def is_authenticated():
    return bool(session.get('uuid') and user_authentication.has_cached_token())


def get_spotify_client():
    return spotipy.Spotify(auth_manager=user_authentication.create_spotify_oauth())


@app.context_processor
def provide_csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    return {'csrf_token': session['csrf_token']}


@app.before_request
def validate_request_security():
    session.pop('access_token', None)
    session.pop('refresh_token', None)

    protected_endpoints = {'generate_queue', 'generate_queue_stream', 'swipe_right'}
    if request.method == 'POST' and request.endpoint in protected_endpoints:
        expected = session.get('csrf_token', '')
        submitted = request.headers.get('X-CSRF-Token', '')
        if not expected or not hmac.compare_digest(
            expected.encode('utf-8'),
            submitted.encode('utf-8')
        ):
            return jsonify({"error": "Invalid or missing CSRF token"}), 400

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/login')
def login():
    user_authentication.clear_cache()
    session.clear()
    session['uuid'] = os.urandom(24).hex()
    session['oauth_state'] = secrets.token_urlsafe(32)

    # Redirect the user to the Spotify authentication URL
    auth_url = user_authentication.get_auth_url(session['oauth_state'])
    return redirect(auth_url)

@app.route('/logout')
def logout():
    user_authentication.clear_cache()
    session.clear()
    return redirect('/')

@app.route('/callback')
def callback():
    # Handle the redirect from Spotify after authentication
    code = request.args.get('code')
    expected_state = session.pop('oauth_state', None)
    received_state = request.args.get('state')
    if (
        not code
        or not expected_state
        or not received_state
        or not hmac.compare_digest(
            expected_state.encode('utf-8'),
            received_state.encode('utf-8')
        )
    ):
        return redirect('/')
    user_authentication.get_tokens(code)
    session.pop('access_token', None)
    session.pop('refresh_token', None)

    sp = get_spotify_client()

    # Retrieve the user's information from Spotify
    user_info = sp.current_user()
    if 'display_name' in user_info and user_info['display_name']:
        name = user_info['display_name']
    else:
        name = user_info['id']

    # Store the username in the session
    session['name'] = name

    # Redirect the user to the main application page
    return redirect('/app')

@app.route('/app')
def app_route():
    # Check if the user is authenticated
    if not is_authenticated():
        return redirect('/login')

    # Retrieve the username from the session
    name = session.get('name')

    return render_template('dashboard.html', name=name)


@app.route('/top-tracks')
def top_tracks():
    # Call the backend to get top tracks
    return render_template('top_tracks.html')

@app.route('/top-tracks/<time_range>')
def get_top_tracks(time_range):
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401
    if time_range not in {'short_term', 'medium_term', 'long_term'}:
        return jsonify({"error": "Invalid time range"}), 400

    sp = get_spotify_client()
    tracks = user_stats.getTopTracks(sp, time_range)
    
    return jsonify(tracks)


@app.route('/top-artists')
def top_artists():
    # Call the backend to get top artists
    return render_template('top_artists.html')


@app.route('/top-artists/<time_range>')
def get_top_artists(time_range):
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401
    if time_range not in {'short_term', 'medium_term', 'long_term'}:
        return jsonify({"error": "Invalid time range"}), 400

    sp = get_spotify_client()
    artists = user_stats.getTopArtists(sp, time_range)

    return jsonify(artists)


@app.route('/listening-trends')
def listening_trends():
    if not is_authenticated():
        return redirect('/login')
    return render_template('listening_trends.html')


@app.route('/api/listening-trends')
def get_listening_trends():
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401

    sp = get_spotify_client()
    try:
        trends = user_stats.getListeningTrends(sp)
    except Exception:
        app.logger.exception("Failed to load listening trends from Spotify")
        return jsonify({"error": "Could not load listening trends from Spotify."}), 502

    return jsonify(trends)


@app.route('/get_user_playlists')
def get_user_playlists():
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401

    sp = get_spotify_client()
    playlist_data = []
    playlists = sp.current_user_playlists(limit=50)
    while playlists:
        playlist_data.extend(
            {"name": playlist['name'], "uri": playlist['uri']}
            for playlist in playlists['items']
        )
        if not playlists.get('next'):
            break
        playlists = sp.next(playlists)
    return jsonify(playlist_data)


@app.route('/discover')
def discover():
    if not is_authenticated():
        return redirect('/login')
    return render_template('discover.html')


@app.route('/api/discover/search_tracks', methods=['GET'])
def search_tracks():
    """Search Spotify tracks for seed selection."""
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401

    query = request.args.get('q', '').strip()
    if not query:
        return jsonify([])

    sp = get_spotify_client()
    results = sp.search(q=query, type='track', limit=5)

    tracks = []
    for track in results['tracks']['items']:
        tracks.append({
            'id': track['id'],
            'uri': track['uri'],
            'name': track['name'],
            'artist': ', '.join(a['name'] for a in track['artists']),
            'album_art': track['album']['images'][-1]['url'] if track['album']['images'] else None
        })

    return jsonify(tracks)


@app.route('/api/discover/generate', methods=['POST'])
def generate_queue():
    """Generate a swipe queue from seed tracks (non-streaming fallback)."""
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401

    sp = get_spotify_client()
    data = request.json or {}
    seed_uris = data.get('seed_uris', [])

    try:
        queue, seeds_used = swipe_discovery.generate_swipe_queue(
            sp,
            seed_uris=seed_uris if seed_uris else None,
            total_tracks=50
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({
        "queue": queue,
        "seeds_used": seeds_used
    })


@app.route('/api/discover/generate_stream', methods=['POST'])
def generate_queue_stream():
    """Generate a swipe queue with Server-Sent Events for progressive loading."""
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401

    sp = get_spotify_client()
    data = request.json or {}
    seed_uris = data.get('seed_uris', [])

    def event_stream():
        try:
            for chunk in swipe_discovery.generate_swipe_queue_streaming(
                sp,
                seed_uris=seed_uris if seed_uris else None,
                total_tracks=50
            ):
                yield f"data: {json.dumps(chunk)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e), 'done': True})}\n\n"

    return Response(event_stream(), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@app.route('/api/discover/swipe_right', methods=['POST'])
def swipe_right():
    """Resolve a recommended track to Spotify and add to liked songs or a playlist."""
    if not is_authenticated():
        return jsonify({"error": "User not authenticated"}), 401

    sp = get_spotify_client()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request body"}), 400
    track_name = data.get('name')
    artist_name = data.get('artist')
    target = data.get('target', 'liked')  # 'liked' or a playlist ID

    if not track_name or not artist_name:
        return jsonify({"error": "Missing track name or artist"}), 400

    # Resolve the recommended track to Spotify
    resolved = swipe_discovery.resolve_track_to_spotify(sp, track_name, artist_name)

    if not resolved:
        return jsonify({"error": "Could not find this track on Spotify", "not_found": True}), 404

    track_id = resolved['id']
    track_uri = resolved['uri']

    try:
        if target == 'liked':
            sp.current_user_saved_tracks_add([track_id])
        else:
            sp.playlist_add_items(target, [track_uri])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({"success": True, "spotify_uri": track_uri})


if __name__ == '__main__':
    app.run(debug=True)