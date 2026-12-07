import unittest

import user_stats


class FakeSpotify:
    def __init__(self):
        self.tracks = {
            'short_term': [
                {'id': 'shared', 'name': 'Shared', 'artists': [{'name': 'Artist A'}]},
                {'id': 'short', 'name': 'Short', 'artists': [{'name': 'Artist B'}]},
            ],
            'medium_term': [
                {'id': 'shared', 'name': 'Shared', 'artists': [{'name': 'Artist A'}]},
                {'id': 'medium', 'name': 'Medium', 'artists': [{'name': 'Artist C'}]},
            ],
            'long_term': [
                {'id': 'shared', 'name': 'Shared', 'artists': [{'name': 'Artist A'}]},
                {'id': 'long', 'name': 'Long', 'artists': [{'name': 'Artist D'}]},
            ],
        }
        self.artists = {
            'short_term': [{'id': 'artist-a', 'name': 'Artist A'}],
            'medium_term': [{'id': 'artist-a', 'name': 'Artist A'}],
            'long_term': [],
        }

    def current_user_top_tracks(self, limit, time_range):
        return {'items': self.tracks[time_range]}

    def current_user_top_artists(self, limit, time_range):
        return {'items': self.artists[time_range]}

    def current_user_recently_played(self, limit):
        return {
            'items': [
                {'played_at': '2026-12-01T10:00:00Z'},
                {'played_at': '2026-12-01T12:00:00Z'},
                {'played_at': '2026-12-02T10:00:00Z'},
            ],
        }


class ListeningTrendsTests(unittest.TestCase):
    def test_builds_rank_comparisons_overlap_and_recent_daily_counts(self):
        result = user_stats.getListeningTrends(FakeSpotify())

        shared_track = next(
            track for track in result['track_rankings'] if track['id'] == 'shared'
        )
        self.assertEqual(shared_track['ranks'], {
            'short_term': 1,
            'medium_term': 1,
            'long_term': 1,
        })
        self.assertEqual([item['value'] for item in result['track_overlap']], [3, 0, 1])
        self.assertEqual(result['recent_play_counts'], [
            {'date': '2026-12-01', 'count': 2},
            {'date': '2026-12-02', 'count': 1},
        ])
        self.assertEqual(result['recent_play_total'], 3)


if __name__ == '__main__':
    unittest.main()
