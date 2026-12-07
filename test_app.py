import os
import re
import unittest
from unittest.mock import patch

os.environ.setdefault('SECRET_KEY', 'unit-test-secret-with-at-least-32-characters')

from flask import session

import mainVibeFM
import user_authentication


class FakeSpotify:
    def current_user_saved_tracks_add(self, track_ids):
        self.saved_track_ids = track_ids

    def current_user(self):
        return {'display_name': 'Test User'}

    def current_user_playlists(self, limit):
        return {
            'items': [{'name': 'First', 'uri': 'spotify:playlist:first'}],
            'next': 'next-page',
        }

    def next(self, page):
        return {
            'items': [{'name': 'Second', 'uri': 'spotify:playlist:second'}],
            'next': None,
        }


class AppBehaviorTests(unittest.TestCase):
    def setUp(self):
        mainVibeFM.app.config['TESTING'] = True
        self.client = mainVibeFM.app.test_client()

    def test_top_tracks_api_returns_json_unauthorized_response(self):
        response = self.client.get('/top-tracks/short_term')

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json['error'], 'User not authenticated')

    def test_missing_server_token_cache_requires_login(self):
        with self.client.session_transaction() as user_session:
            user_session['uuid'] = 'missing-cache-session'

        response = self.client.get('/app')

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, '/login')

    def test_invalid_time_range_is_rejected_without_spotify_call(self):
        with patch.object(mainVibeFM, 'is_authenticated', return_value=True):
            with patch.object(mainVibeFM, 'get_spotify_client') as get_spotify_client:
                response = self.client.get('/top-tracks/invalid')

        self.assertEqual(response.status_code, 400)
        get_spotify_client.assert_not_called()

    def test_discovery_post_requires_csrf_token(self):
        response = self.client.post(
            '/api/discover/swipe_right',
            json={'name': 'Track', 'artist': 'Artist'},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json['error'], 'Invalid or missing CSRF token')

    def test_discovery_page_token_authorizes_track_save(self):
        with patch.object(mainVibeFM, 'is_authenticated', return_value=True):
            page = self.client.get('/discover')

        match = re.search(
            r'<meta name="csrf-token" content="([^"]+)"',
            page.get_data(as_text=True),
        )
        self.assertIsNotNone(match)

        with patch.object(mainVibeFM, 'is_authenticated', return_value=True):
            with patch.object(mainVibeFM, 'get_spotify_client', return_value=FakeSpotify()):
                with patch.object(
                    mainVibeFM.swipe_discovery,
                    'resolve_track_to_spotify',
                    return_value={'id': 'track-id', 'uri': 'spotify:track:track-id'},
                ):
                    response = self.client.post(
                        '/api/discover/swipe_right',
                        headers={'X-CSRF-Token': match.group(1)},
                        json={'name': 'Track', 'artist': 'Artist', 'target': 'liked'},
                    )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json['success'])

    def test_callback_keeps_oauth_tokens_out_of_session(self):
        with self.client.session_transaction() as user_session:
            user_session['uuid'] = 'test-session'
            user_session['oauth_state'] = 'expected-state'
            user_session['access_token'] = 'old-access-token'
            user_session['refresh_token'] = 'old-refresh-token'

        with patch.object(user_authentication, 'get_tokens'):
            with patch.object(mainVibeFM, 'get_spotify_client', return_value=FakeSpotify()):
                response = self.client.get(
                    '/callback?code=authorization-code&state=expected-state'
                )

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as user_session:
            self.assertNotIn('access_token', user_session)
            self.assertNotIn('refresh_token', user_session)
            self.assertEqual(user_session['name'], 'Test User')

    def test_callback_rejects_mismatched_oauth_state(self):
        with self.client.session_transaction() as user_session:
            user_session['uuid'] = 'test-session'
            user_session['oauth_state'] = 'expected-state'

        with patch.object(user_authentication, 'get_tokens') as get_tokens:
            response = self.client.get(
                '/callback?code=authorization-code&state=attacker-state'
            )

        self.assertEqual(response.status_code, 302)
        get_tokens.assert_not_called()

    def test_login_sends_random_oauth_state_to_provider(self):
        with patch.object(
            user_authentication,
            'get_auth_url',
            return_value='https://accounts.spotify.com/authorize',
        ) as get_auth_url:
            response = self.client.get('/login')

        self.assertEqual(response.status_code, 302)
        state = get_auth_url.call_args.args[0]
        self.assertGreaterEqual(len(state), 32)
        with self.client.session_transaction() as user_session:
            self.assertEqual(user_session['oauth_state'], state)

    def test_legacy_cookie_tokens_are_removed(self):
        with self.client.session_transaction() as user_session:
            user_session['access_token'] = 'legacy-access-token'
            user_session['refresh_token'] = 'legacy-refresh-token'

        self.client.get('/')

        with self.client.session_transaction() as user_session:
            self.assertNotIn('access_token', user_session)
            self.assertNotIn('refresh_token', user_session)

    def test_logout_clears_cache_before_discarding_session_id(self):
        with self.client.session_transaction() as user_session:
            user_session['uuid'] = 'test-session'

        seen_session_ids = []
        with patch.object(
            user_authentication,
            'clear_cache',
            side_effect=lambda: seen_session_ids.append(session.get('uuid')),
        ):
            response = self.client.get('/logout')

        self.assertEqual(response.status_code, 302)
        self.assertEqual(seen_session_ids, ['test-session'])

    def test_playlist_picker_follows_all_pages(self):
        with patch.object(mainVibeFM, 'is_authenticated', return_value=True):
            with patch.object(mainVibeFM, 'get_spotify_client', return_value=FakeSpotify()):
                response = self.client.get('/get_user_playlists')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [playlist['name'] for playlist in response.json],
            ['First', 'Second'],
        )


if __name__ == '__main__':
    unittest.main()
