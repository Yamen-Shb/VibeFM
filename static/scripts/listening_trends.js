document.addEventListener('DOMContentLoaded', function () {
    const loading = document.getElementById('trends-loading');
    const error = document.getElementById('trends-error');
    const content = document.getElementById('trends-content');
    const ranges = [
        { key: 'short_term', label: '4w' },
        { key: 'medium_term', label: '6m' },
        { key: 'long_term', label: '1y' }
    ];

    fetch('/api/listening-trends')
        .then(async function (response) {
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Could not load listening trends.');
            }
            return data;
        })
        .then(function (data) {
            renderRankChart('artist-rank-chart', data.artist_rankings, 'artist');
            renderRankChart('track-rank-chart', data.track_rankings, 'track');
            renderCountChart('track-overlap-chart', data.track_overlap, 'tracks');
            renderCountChart(
                'recent-play-chart',
                (data.recent_play_counts || []).slice(-14).map(function (item) {
                    return {
                        label: formatDate(item.date),
                        value: item.count
                    };
                }),
                'plays'
            );
            document.getElementById('recent-play-caption').textContent =
                'Grouped by day from ' + data.recent_play_total + ' recent plays returned by Spotify.';
            loading.classList.add('hidden');
            content.classList.remove('hidden');
        })
        .catch(function (err) {
            loading.classList.add('hidden');
            error.textContent = err.message;
            error.classList.remove('hidden');
        });

    function renderRankChart(elementId, entries, type) {
        const chart = document.getElementById(elementId);
        const ranked = (entries || []).map(function (entry) {
            const values = ranges
                .map(function (range) { return entry.ranks[range.key]; })
                .filter(Boolean);
            return { entry: entry, bestRank: Math.min.apply(null, values) };
        }).filter(function (item) {
            return Number.isFinite(item.bestRank);
        }).sort(function (a, b) {
            return a.bestRank - b.bestRank;
        }).slice(0, 8);

        if (ranked.length === 0) {
            showEmptyState(chart, 'No ranking data available yet.');
            return;
        }

        ranked.forEach(function (item) {
            const row = document.createElement('div');
            row.className = 'rank-entry';
            row.setAttribute('role', 'listitem');

            const title = document.createElement('div');
            title.className = 'rank-entry-title';
            title.textContent = item.entry.name;
            row.appendChild(title);

            if (type === 'track' && item.entry.artists) {
                const subtitle = document.createElement('div');
                subtitle.className = 'rank-entry-subtitle';
                subtitle.textContent = item.entry.artists;
                row.appendChild(subtitle);
            }

            const series = document.createElement('div');
            series.className = 'rank-series';
            ranges.forEach(function (range) {
                const rank = item.entry.ranks[range.key];
                const seriesRow = document.createElement('div');
                seriesRow.className = 'rank-series-row';

                const rangeLabel = document.createElement('span');
                rangeLabel.className = 'rank-range-label';
                rangeLabel.textContent = range.label;
                seriesRow.appendChild(rangeLabel);

                if (rank) {
                    const track = document.createElement('div');
                    track.className = 'rank-bar-track';
                    track.setAttribute('role', 'img');
                    track.setAttribute('aria-label', range.label + ' rank ' + rank);

                    const fill = document.createElement('div');
                    fill.className = 'rank-bar-fill';
                    fill.dataset.range = range.key;
                    fill.style.width = Math.max(3, ((51 - rank) / 50) * 100) + '%';
                    track.appendChild(fill);
                    seriesRow.appendChild(track);

                    const value = document.createElement('span');
                    value.className = 'rank-value';
                    value.textContent = '#' + rank;
                    seriesRow.appendChild(value);
                } else {
                    const missing = document.createElement('span');
                    missing.className = 'rank-missing';
                    missing.textContent = '—';
                    missing.setAttribute('aria-label', 'Not in top 50');
                    seriesRow.appendChild(missing);
                }

                series.appendChild(seriesRow);
            });
            row.appendChild(series);
            chart.appendChild(row);
        });
    }

    function renderCountChart(elementId, entries, unit) {
        const chart = document.getElementById(elementId);
        if (!entries || entries.length === 0) {
            showEmptyState(chart, 'No recent data available.');
            return;
        }

        const maxValue = Math.max.apply(null, entries.map(function (entry) {
            return entry.value;
        })) || 1;

        entries.forEach(function (entry) {
            const row = document.createElement('div');
            row.className = 'count-entry';
            row.setAttribute('role', 'listitem');

            const label = document.createElement('span');
            label.className = 'count-label';
            label.textContent = entry.label;
            row.appendChild(label);

            const track = document.createElement('div');
            track.className = 'count-bar-track';
            track.setAttribute('role', 'img');
            track.setAttribute('aria-label', entry.label + ': ' + entry.value + ' ' + unit);

            const fill = document.createElement('div');
            fill.className = 'count-bar-fill';
            fill.style.width = (entry.value / maxValue) * 100 + '%';
            track.appendChild(fill);
            row.appendChild(track);

            const value = document.createElement('span');
            value.className = 'count-value';
            value.textContent = entry.value;
            row.appendChild(value);
            chart.appendChild(row);
        });
    }

    function showEmptyState(container, message) {
        const empty = document.createElement('p');
        empty.className = 'chart-empty';
        empty.textContent = message;
        container.appendChild(empty);
    }

    function formatDate(dateString) {
        return new Date(dateString + 'T00:00:00Z').toLocaleDateString(undefined, {
            month: 'short',
            day: 'numeric',
            timeZone: 'UTC'
        });
    }
});
