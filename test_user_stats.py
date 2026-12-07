import unittest

import user_stats


class EmptyArtworkSpotify:
    def current_user_top_tracks(self, limit, time_range):
        return {
            'items': [{
                'name': 'Track',
                'album': {'images': []},
                'artists': [{'name': 'Artist'}],
            }],
        }

    def current_user_top_artists(self, limit, time_range):
        return {
            'items': [{
                'name': 'Artist',
                'images': [],
            }],
        }


class TopListArtworkTests(unittest.TestCase):
    def test_missing_track_and_artist_artwork_is_supported(self):
        spotify = EmptyArtworkSpotify()

        self.assertIsNone(user_stats.getTopTracks(spotify, 'short_term')[0]['image'])
        self.assertIsNone(user_stats.getTopArtists(spotify, 'short_term')[0]['image'])


if __name__ == '__main__':
    unittest.main()
