import logging
import random
import requests

logger = logging.getLogger(__name__)
DEEZER_BASE_URL = "https://api.deezer.com"
DEEZER_SEARCH_URL = "https://api.deezer.com/search"


def get_random_liked_seeds(sp, count=5):
    """
    Pick random liked songs to use as seeds.
    Falls back to top tracks if user has no liked songs.
    """
    results = sp.current_user_saved_tracks(limit=1, offset=0)
    total = results.get('total', 0)

    if total == 0:
        return _get_top_track_seeds(sp, count)

    sample_size = min(count, total)
    offsets = random.sample(range(total), sample_size)

    seeds = []
    for offset in offsets:
        result = sp.current_user_saved_tracks(limit=1, offset=offset)
        if result['items']:
            track = result['items'][0]['track']
            seeds.append({
                'id': track['id'],
                'uri': track['uri'],
                'name': track['name'],
                'artist': track['artists'][0]['name']
            })

    return seeds


def _get_top_track_seeds(sp, count=5):
    """
    Fallback seed source: user's top tracks.
    """
    results = sp.current_user_top_tracks(limit=count, time_range='medium_term')
    seeds = []
    for track in results.get('items', []):
        seeds.append({
            'id': track['id'],
            'uri': track['uri'],
            'name': track['name'],
            'artist': track['artists'][0]['name']
        })
    return seeds


def get_deezer_radio_tracks(seed_tracks, tracks_per_seed=20):
    """
    Fetch artist-radio recommendations from Deezer for each seed artist.
    Returns tracks with album art and previews included in the radio response.
    """
    results = []
    seen = set()
    seed_keys = {
        (seed['name'].strip().casefold(), seed['artist'].strip().casefold())
        for seed in seed_tracks
    }

    for seed in seed_tracks:
        try:
            artist_response = requests.get(
                f"{DEEZER_BASE_URL}/search/artist",
                params={"q": seed['artist'], "limit": 5},
                timeout=10,
            )
            artist_response.raise_for_status()
            artist_data = artist_response.json()
            if artist_data.get("error"):
                logger.warning(
                    "Deezer artist search failed: %s",
                    artist_data["error"].get("message", "unknown error"),
                )
                continue

            artists = artist_data.get("data") or []
            seed_artist = seed['artist'].strip().casefold()
            artist = next(
                (item for item in artists if item.get("name", "").strip().casefold() == seed_artist),
                None,
            )
            if not artist:
                logger.info("Deezer could not match seed artist %r.", seed['artist'])
                continue

            radio_response = requests.get(
                f"{DEEZER_BASE_URL}/artist/{artist['id']}/radio",
                params={"limit": tracks_per_seed},
                timeout=10,
            )
            radio_response.raise_for_status()
            radio_data = radio_response.json()
            if radio_data.get("error"):
                logger.warning(
                    "Deezer artist radio failed: %s",
                    radio_data["error"].get("message", "unknown error"),
                )
                continue

            for track in radio_data.get("data") or []:
                track_artist = (track.get("artist") or {}).get("name", "")
                name = track.get("title")
                if not name or not track_artist:
                    continue
                key = (name.strip().casefold(), track_artist.strip().casefold())
                if key in seen or key in seed_keys:
                    continue
                seen.add(key)

                album = track.get("album") or {}
                results.append({
                    'name': name,
                    'artist': track_artist,
                    'album': album.get('title', ''),
                    'album_art': album.get('cover_big') or album.get('cover_medium'),
                    'preview_url': track.get('preview') or None,
                })
        except requests.RequestException as exc:
            logger.warning("Deezer recommendation request failed (%s).", type(exc).__name__)
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Deezer returned an unexpected response (%s).", type(exc).__name__)

    return results


def enrich_with_deezer(tracks):
    """
    Enrich tracks with album art and 30-second preview URLs from Deezer.
    No API key is needed.
    """
    for track in tracks:
        if track.get('album_art') and track.get('preview_url'):
            continue

        try:
            query = f"{track['name']} {track['artist']}"
            response = requests.get(
                DEEZER_SEARCH_URL,
                params={"q": query, "limit": 1},
                timeout=5
            )
            data = response.json()

            if data.get('data') and len(data['data']) > 0:
                result = data['data'][0]
                track['album_art'] = (
                    result.get('album', {}).get('cover_big')
                    or result.get('album', {}).get('cover_medium')
                )
                track['album'] = result.get('album', {}).get('title', '')
                track['preview_url'] = result.get('preview') or None
            else:
                track['album_art'] = None
                track['album'] = ''
                track['preview_url'] = None
        except (requests.RequestException, KeyError, ValueError):
            track['album_art'] = None
            track['album'] = ''
            track['preview_url'] = None

    return tracks


def resolve_track_to_spotify(sp, track_name, artist_name):
    """
    Resolve a recommended track to a Spotify URI.
    Called only when the user swipes right (likes a track).
    
    Returns:
        dict with 'uri' and 'id' if found, or None
    """
    try:
        query = f"track:{track_name} artist:{artist_name}"
        results = sp.search(q=query, type='track', limit=1)

        if results['tracks']['items']:
            track = results['tracks']['items'][0]
            return {
                'id': track['id'],
                'uri': track['uri'],
                'name': track['name'],
                'artist': ', '.join(a['name'] for a in track['artists']),
            }
    except Exception:
        pass

    return None


def generate_swipe_queue(sp, seed_tracks=None, seed_uris=None, total_tracks=50):
    """
    Generate a shuffled queue of tracks for the swipe feature.
    Returns recommended track data (no Spotify resolution needed upfront).
    
    Returns:
        Tuple of (queue list, seeds used list)
    """
    # If URIs provided, resolve them to name/artist
    if seed_uris and not seed_tracks:
        seed_tracks = []
        for uri in seed_uris[:5]:
            track_id = uri.split(":")[-1]
            try:
                track = sp.track(track_id)
                seed_tracks.append({
                    'id': track['id'],
                    'uri': track['uri'],
                    'name': track['name'],
                    'artist': track['artists'][0]['name']
                })
            except Exception:
                continue

    # If no seeds provided, pick random liked songs (falls back to top tracks)
    if not seed_tracks:
        seed_tracks = get_random_liked_seeds(sp, count=5)

    if not seed_tracks:
        return [], []

    tracks_per_seed = (total_tracks // len(seed_tracks)) + 3

    similar_tracks = get_deezer_radio_tracks(seed_tracks, tracks_per_seed)

    if not similar_tracks:
        return [], seed_tracks

    # Shuffle
    random.shuffle(similar_tracks)
    similar_tracks = similar_tracks[:total_tracks]

    # Enrich with album art + preview from Deezer
    enriched = enrich_with_deezer(similar_tracks)

    # Build queue — assign unique IDs for frontend tracking
    queue = []
    for i, track in enumerate(enriched):
        queue.append({
            'queue_id': i,  # Frontend identifier (not a Spotify ID)
            'name': track['name'],
            'artist': track['artist'],
            'album': track.get('album', ''),
            'album_art': track.get('album_art'),
            'preview_url': track.get('preview_url'),
        })

    return queue, seed_tracks


def generate_swipe_queue_streaming(sp, seed_tracks=None, seed_uris=None, total_tracks=50):
    """
    Generator that yields small batches of tracks progressively.
    First batch is yielded quickly (~5 tracks) so the UI can start immediately.
    Remaining tracks are enriched via Deezer and yielded in small batches.
    """
    # If URIs provided, resolve them to name/artist
    if seed_uris and not seed_tracks:
        seed_tracks = []
        for uri in seed_uris[:5]:
            track_id = uri.split(":")[-1]
            try:
                track = sp.track(track_id)
                seed_tracks.append({
                    'id': track['id'],
                    'uri': track['uri'],
                    'name': track['name'],
                    'artist': track['artists'][0]['name']
                })
            except Exception:
                continue

    if not seed_tracks:
        seed_tracks = get_random_liked_seeds(sp, count=5)

    if not seed_tracks:
        yield {"batch": [], "seeds_used": [], "done": True}
        return

    tracks_per_seed = (total_tracks // len(seed_tracks)) + 3

    # Phase 1: Gather Deezer radio recommendations before enrichment.
    all_similar = get_deezer_radio_tracks(seed_tracks, tracks_per_seed)

    # Shuffle all tracks together for variety
    random.shuffle(all_similar)
    all_similar = all_similar[:total_tracks]

    if not all_similar:
        yield {"batch": [], "seeds_used": seed_tracks, "done": True}
        return

    # Phase 2: Enrich via Deezer and yield in small batches
    FIRST_BATCH_SIZE = 5
    BATCH_SIZE = 10
    queue_id = 0

    # First small batch — gets UI going fast
    first_chunk = all_similar[:FIRST_BATCH_SIZE]
    rest = all_similar[FIRST_BATCH_SIZE:]

    enriched = enrich_with_deezer(first_chunk)
    batch = []
    for track in enriched:
        if track.get('preview_url') is None:
            continue  # Skip tracks without previews to improve UX
        
        batch.append({
            'queue_id': queue_id,
            'name': track['name'],
            'artist': track['artist'],
            'album': track.get('album', ''),
            'album_art': track.get('album_art'),
            'preview_url': track.get('preview_url'),
        })
        queue_id += 1

    yield {
        "batch": batch,
        "seeds_used": seed_tracks,
        "done": len(rest) == 0,
    }

    # Remaining batches
    for i in range(0, len(rest), BATCH_SIZE):
        chunk = rest[i:i + BATCH_SIZE]
        enriched = enrich_with_deezer(chunk)

        batch = []
        for track in enriched:
            if track.get('preview_url') is None:
                continue  # Skip tracks without previews to improve UX

            batch.append({
                'queue_id': queue_id,
                'name': track['name'],
                'artist': track['artist'],
                'album': track.get('album', ''),
                'album_art': track.get('album_art'),
                'preview_url': track.get('preview_url'),
            })
            queue_id += 1

        done = (i + BATCH_SIZE) >= len(rest)

        yield {
            "batch": batch,
            "seeds_used": seed_tracks,
            "done": done,
        }
