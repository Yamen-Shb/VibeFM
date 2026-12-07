from datetime import datetime, timezone


# Get the user's top tracks
def getTopTracks(sp, timeRange):
    results = sp.current_user_top_tracks(limit=50, time_range=timeRange)
    topTracks = []

    if 'items' in results and results['items']:
        topTracks.extend(results['items'])

    tracksInfo = [
        {
            'name': track['name'],
            'image': track['album']['images'][0]['url'] if track['album']['images'] else None,
            'artists': ', '.join(artist['name'] for artist in track['artists'])
        }
        for track in topTracks
    ]

    return tracksInfo


def getTopArtists(sp, timeRange):
    results = sp.current_user_top_artists(limit=50, time_range=timeRange)
    topArtists = []

    if 'items' in results and results['items']:
        topArtists.extend(results['items'])

    topArtistsInfo = [
        {
            'name': artist['name'],
            'image': artist['images'][0]['url'] if artist['images'] else None
        }
        for artist in topArtists
    ]

    return topArtistsInfo


def getListeningTrends(sp):
    """Build listening comparisons from Spotify's current ranking snapshots."""
    time_ranges = ('short_term', 'medium_term', 'long_term')
    track_rankings = {}
    artist_rankings = {}

    for time_range in time_ranges:
        tracks = sp.current_user_top_tracks(limit=50, time_range=time_range).get('items', [])
        for rank, track in enumerate(tracks, start=1):
            track_id = track.get('id')
            if not track_id:
                continue

            entry = track_rankings.setdefault(track_id, {
                'id': track_id,
                'name': track.get('name', ''),
                'artists': ', '.join(artist.get('name', '') for artist in track.get('artists', [])),
                'ranks': {},
            })
            entry['ranks'][time_range] = rank

        artists = sp.current_user_top_artists(limit=50, time_range=time_range).get('items', [])
        for rank, artist in enumerate(artists, start=1):
            artist_id = artist.get('id')
            if not artist_id:
                continue

            entry = artist_rankings.setdefault(artist_id, {
                'id': artist_id,
                'name': artist.get('name', ''),
                'ranks': {},
            })
            entry['ranks'][time_range] = rank

    range_counts = {1: 0, 2: 0, 3: 0}
    for track in track_rankings.values():
        range_counts[len(track['ranks'])] += 1

    recent_items = sp.current_user_recently_played(limit=50).get('items', [])
    plays_by_day = {}
    for item in recent_items:
        played_at = item.get('played_at')
        if not played_at:
            continue
        try:
            played_date = datetime.fromisoformat(
                played_at.replace('Z', '+00:00')
            ).astimezone(timezone.utc).date().isoformat()
        except (AttributeError, ValueError):
            continue
        plays_by_day[played_date] = plays_by_day.get(played_date, 0) + 1

    return {
        'artist_rankings': list(artist_rankings.values()),
        'track_rankings': list(track_rankings.values()),
        'track_overlap': [
            {'label': 'One time range', 'value': range_counts[1]},
            {'label': 'Two time ranges', 'value': range_counts[2]},
            {'label': 'All three ranges', 'value': range_counts[3]},
        ],
        'recent_play_counts': [
            {'date': date, 'count': count}
            for date, count in sorted(plays_by_day.items())
        ],
        'recent_play_total': sum(plays_by_day.values()),
    }