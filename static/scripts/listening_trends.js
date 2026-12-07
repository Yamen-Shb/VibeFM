document.addEventListener('DOMContentLoaded', function () {
    const loading = document.getElementById('trends-loading');
    const error = document.getElementById('trends-error');
    const errorMessage = document.getElementById('trends-error-message');
    const content = document.getElementById('trends-content');
    const refreshButton = document.getElementById('refresh-trends');
    const retryButton = document.getElementById('retry-trends');
    const rankChart = document.getElementById('rank-chart');
    const rankListTitle = document.getElementById('rank-list-title');
    const rankListCount = document.getElementById('rank-list-count');
    const rankExpand = document.getElementById('rank-expand');
    const detailTitle = document.getElementById('detail-title');
    const detailSubtitle = document.getElementById('detail-subtitle');
    const detailCurrentLabel = document.getElementById('detail-current-label');
    const detailCurrentRank = document.getElementById('detail-current-rank');
    const detailMovement = document.getElementById('detail-movement');
    const detailComparison = document.getElementById('detail-comparison');
    const activityChart = document.getElementById('recent-play-chart');
    const activitySelection = document.getElementById('recent-play-selection');
    const overlapOptions = document.getElementById('overlap-options');
    const overlapTrackList = document.getElementById('overlap-track-list');

    const ranges = [
        { key: 'short_term', label: '4 weeks', shortLabel: '4w' },
        { key: 'medium_term', label: '6 months', shortLabel: '6m' },
        { key: 'long_term', label: '1 year', shortLabel: '1y' }
    ];
    const overlapGroups = [
        { count: 1, label: 'One window', compactLabel: '1 WINDOW' },
        { count: 2, label: 'Two windows', compactLabel: '2 WINDOWS' },
        { count: 3, label: 'All three', compactLabel: 'ALL 3' }
    ];

    let snapshot = null;
    let activeKind = 'artist_rankings';
    let activeRange = 'short_term';
    let selectedId = null;
    let selectedOverlap = 3;
    let selectedDay = null;
    let showAllRanks = false;

    document.querySelectorAll('[data-kind]').forEach(function (button) {
        button.addEventListener('click', function () {
            activeKind = button.dataset.kind;
            selectedId = null;
            showAllRanks = false;
            updatePressedState('[data-kind]', 'kind', activeKind);
            renderRankExplorer();
        });
    });

    document.querySelectorAll('[data-range]').forEach(function (button) {
        button.addEventListener('click', function () {
            activeRange = button.dataset.range;
            showAllRanks = false;
            updatePressedState('[data-range]', 'range', activeRange);
            renderRankExplorer();
        });
    });

    rankExpand.addEventListener('click', function () {
        showAllRanks = !showAllRanks;
        renderRankExplorer();
    });

    refreshButton.addEventListener('click', loadSnapshot);
    retryButton.addEventListener('click', loadSnapshot);
    loadSnapshot();

    async function loadSnapshot() {
        refreshButton.disabled = true;
        refreshButton.classList.add('is-refreshing');
        error.classList.add('hidden');
        if (!snapshot) {
            loading.textContent = 'Gathering your listening snapshot…';
            loading.classList.remove('hidden');
        }

        try {
            const response = await fetch('/api/listening-trends', { cache: 'no-store' });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Could not load your listening snapshot.');
            }

            snapshot = data;
            renderSummary();
            renderRankExplorer();
            renderActivity();
            renderOverlap();
            loading.classList.add('hidden');
            content.classList.remove('hidden');
        } catch (loadError) {
            if (!snapshot) {
                loading.classList.add('hidden');
                content.classList.add('hidden');
            }
            errorMessage.textContent = loadError.message || 'Could not load your listening snapshot.';
            error.classList.remove('hidden');
        } finally {
            refreshButton.disabled = false;
            refreshButton.classList.remove('is-refreshing');
        }
    }

    function updatePressedState(selector, attribute, value) {
        document.querySelectorAll(selector).forEach(function (button) {
            const selected = button.dataset[attribute] === value;
            button.classList.toggle('active', selected);
            button.setAttribute('aria-pressed', String(selected));
        });
    }

    function renderSummary() {
        document.getElementById('artist-total').textContent =
            (snapshot.artist_rankings || []).length;
        document.getElementById('track-total').textContent =
            (snapshot.track_rankings || []).length;
        document.getElementById('recent-total').textContent =
            snapshot.recent_play_total || 0;
    }

    function renderRankExplorer() {
        const entries = snapshot && Array.isArray(snapshot[activeKind])
            ? snapshot[activeKind]
            : [];
        const ranked = entries
            .filter(function (entry) {
                return Number.isInteger(entry.ranks && entry.ranks[activeRange]);
            })
            .sort(function (a, b) {
                return a.ranks[activeRange] - b.ranks[activeRange];
            });
        const selectedIsVisible = ranked.some(function (entry) {
            return entry.id === selectedId;
        });
        if (!selectedIsVisible) {
            selectedId = ranked.length ? ranked[0].id : null;
        }

        const range = getRange(activeRange);
        const kindLabel = activeKind === 'artist_rankings' ? 'ARTISTS' : 'TRACKS';
        rankListTitle.textContent = kindLabel + ' · LAST ' + range.label.toUpperCase();
        rankListCount.textContent = ranked.length
            ? 'TOP ' + Math.min(ranked.length, 50)
            : 'NO RANKINGS';

        rankChart.replaceChildren();
        if (!ranked.length) {
            appendEmpty(rankChart, 'No rankings in this window yet.');
            rankExpand.classList.add('hidden');
            renderDetail(null);
            return;
        }

        const visibleEntries = showAllRanks ? ranked : ranked.slice(0, 8);
        visibleEntries.forEach(function (entry) {
            const rank = entry.ranks[activeRange];
            const row = document.createElement('button');
            row.className = 'rank-row' + (entry.id === selectedId ? ' selected' : '');
            row.type = 'button';
            row.setAttribute('aria-pressed', String(entry.id === selectedId));
            row.dataset.id = entry.id;
            row.dataset.range = activeRange;
            row.setAttribute('aria-label', entry.name + ', rank ' + rank);

            const place = document.createElement('span');
            place.className = 'rank-place';
            place.textContent = String(rank).padStart(2, '0');
            row.appendChild(place);

            const identity = document.createElement('span');
            identity.className = 'rank-identity';
            const name = document.createElement('span');
            name.className = 'rank-name';
            name.textContent = entry.name;
            identity.appendChild(name);
            if (activeKind === 'track_rankings' && entry.artists) {
                const artist = document.createElement('span');
                artist.className = 'rank-artist';
                artist.textContent = entry.artists;
                identity.appendChild(artist);
            }
            row.appendChild(identity);

            const bar = document.createElement('span');
            bar.className = 'rank-bar-track';
            bar.setAttribute('aria-hidden', 'true');
            const fill = document.createElement('span');
            fill.className = 'rank-bar-fill';
            fill.style.setProperty('--rank-width', rankWidth(rank));
            bar.appendChild(fill);
            row.appendChild(bar);

            const value = document.createElement('span');
            value.className = 'rank-value';
            value.textContent = '#' + rank;
            row.appendChild(value);

            row.addEventListener('click', function () {
                selectedId = entry.id;
                renderRankExplorer();
            });
            rankChart.appendChild(row);
        });

        rankExpand.classList.toggle('hidden', ranked.length <= 8);
        rankExpand.textContent = showAllRanks ? 'Show less' : 'Show all ' + ranked.length;
        renderDetail(entries.find(function (entry) {
            return entry.id === selectedId;
        }) || null);
    }

    function renderDetail(entry) {
        detailComparison.replaceChildren();
        if (!entry) {
            detailTitle.textContent = 'Nothing in this window yet';
            detailSubtitle.textContent = 'Try another time range or switch between artists and tracks.';
            detailCurrentLabel.textContent = getRange(activeRange).label + ' position';
            detailCurrentRank.textContent = '—';
            detailMovement.textContent = '';
            return;
        }

        const currentRank = entry.ranks[activeRange];
        detailTitle.textContent = entry.name;
        detailSubtitle.textContent = activeKind === 'track_rankings'
            ? (entry.artists || 'Track')
            : 'Artist ranking';
        detailCurrentLabel.textContent = getRange(activeRange).label + ' position';
        detailCurrentRank.textContent = currentRank ? '#' + currentRank : '—';

        const shortRank = entry.ranks.short_term;
        const longRank = entry.ranks.long_term;
        if (shortRank && longRank) {
            const difference = longRank - shortRank;
            if (difference > 0) {
                detailMovement.textContent =
                    difference + ' places higher in 4 weeks than in the 1-year window.';
            } else if (difference < 0) {
                detailMovement.textContent =
                    Math.abs(difference) + ' places lower in 4 weeks than in the 1-year window.';
            } else {
                detailMovement.textContent = 'Holding the same position in both windows.';
            }
        } else {
            detailMovement.textContent = 'Not present in every window’s top 50.';
        }

        ranges.forEach(function (range) {
            const rank = entry.ranks[range.key];
            const row = document.createElement('div');
            row.className = 'comparison-row';
            row.dataset.range = range.key;

            const label = document.createElement('span');
            label.className = 'comparison-label';
            label.textContent = range.shortLabel;
            row.appendChild(label);

            const track = document.createElement('span');
            track.className = 'comparison-track';
            track.setAttribute('aria-hidden', 'true');
            const fill = document.createElement('span');
            fill.className = 'comparison-fill';
            fill.style.setProperty('--rank-width', rank ? rankWidth(rank) : '0%');
            track.appendChild(fill);
            row.appendChild(track);

            const value = document.createElement('span');
            value.className = 'comparison-rank';
            value.textContent = rank ? '#' + rank : '—';
            row.appendChild(value);
            detailComparison.appendChild(row);
        });
    }

    function renderActivity() {
        const entries = Array.isArray(snapshot.recent_play_counts)
            ? snapshot.recent_play_counts.slice(-14)
            : [];
        activityChart.replaceChildren();
        if (!entries.length) {
            appendEmpty(activityChart, 'Spotify did not return recent plays.');
            activitySelection.textContent = '';
            return;
        }

        const maxValue = Math.max.apply(null, entries.map(function (entry) {
            return entry.count;
        })) || 1;
        if (!entries.some(function (entry) { return entry.date === selectedDay; })) {
            selectedDay = entries[entries.length - 1].date;
        }

        entries.forEach(function (entry) {
            const dateLabel = formatDate(entry.date);
            const button = document.createElement('button');
            button.className = 'activity-column' +
                (entry.date === selectedDay ? ' selected' : '');
            button.type = 'button';
            button.setAttribute('aria-pressed', String(entry.date === selectedDay));
            button.setAttribute('aria-label', dateLabel + ': ' + entry.count + ' plays');
            button.title = dateLabel + ': ' + entry.count + ' plays';

            const count = document.createElement('span');
            count.className = 'activity-count';
            count.textContent = entry.count;
            button.appendChild(count);

            const track = document.createElement('span');
            track.className = 'activity-track';
            track.setAttribute('aria-hidden', 'true');
            const fill = document.createElement('span');
            fill.className = 'activity-fill';
            fill.style.setProperty('--bar-height', Math.max(3, (entry.count / maxValue) * 100) + '%');
            track.appendChild(fill);
            button.appendChild(track);

            const day = document.createElement('span');
            day.className = 'activity-date';
            day.textContent = dateLabel.split(' ')[1];
            button.appendChild(day);

            button.addEventListener('click', function () {
                selectedDay = entry.date;
                renderActivity();
            });
            activityChart.appendChild(button);
        });

        const selectedEntry = entries.find(function (entry) {
            return entry.date === selectedDay;
        });
        activitySelection.textContent = selectedEntry
            ? formatDate(selectedEntry.date) + ' · ' + selectedEntry.count +
                (selectedEntry.count === 1 ? ' play' : ' plays')
            : '';
    }

    function renderOverlap() {
        const tracks = Array.isArray(snapshot.track_rankings)
            ? snapshot.track_rankings
            : [];
        const grouped = overlapGroups.map(function (group) {
            return {
                group: group,
                tracks: tracks.filter(function (track) {
                    return Object.keys(track.ranks || {}).length === group.count;
                })
            };
        });
        if (!grouped.some(function (item) { return item.group.count === selectedOverlap && item.tracks.length; })) {
            const populated = grouped.find(function (item) { return item.tracks.length; });
            selectedOverlap = populated ? populated.group.count : 3;
        }

        overlapOptions.replaceChildren();
        grouped.forEach(function (item) {
            const button = document.createElement('button');
            const selected = item.group.count === selectedOverlap;
            button.className = 'overlap-option' + (selected ? ' active' : '');
            button.type = 'button';
            button.setAttribute('aria-pressed', String(selected));
            button.setAttribute(
                'aria-label',
                item.tracks.length + ' tracks in ' + item.group.label.toLowerCase()
            );
            const label = document.createElement('span');
            label.className = 'overlap-option-label';
            label.textContent = item.group.compactLabel;
            const count = document.createElement('strong');
            count.className = 'overlap-option-count';
            count.textContent = item.tracks.length;
            button.append(label, count);
            button.addEventListener('click', function () {
                selectedOverlap = item.group.count;
                renderOverlap();
            });
            overlapOptions.appendChild(button);
        });

        renderOverlapTracks(grouped.find(function (item) {
            return item.group.count === selectedOverlap;
        }).tracks);
    }

    function renderOverlapTracks(tracks) {
        overlapTrackList.replaceChildren();
        if (!tracks.length) {
            appendEmpty(overlapTrackList, 'No tracks in this group yet.');
            return;
        }

        const heading = document.createElement('p');
        heading.className = 'overlap-list-heading';
        heading.textContent = 'A few from this group';
        overlapTrackList.appendChild(heading);

        tracks.sort(function (a, b) {
            return bestRank(a) - bestRank(b);
        }).slice(0, 5).forEach(function (track) {
            const row = document.createElement('div');
            row.className = 'overlap-track';
            const copy = document.createElement('div');
            copy.className = 'overlap-track-copy';
            const name = document.createElement('span');
            name.className = 'overlap-track-name';
            name.textContent = track.name;
            const artist = document.createElement('span');
            artist.className = 'overlap-track-artist';
            artist.textContent = track.artists || '';
            copy.append(name, artist);
            row.appendChild(copy);

            const ranks = document.createElement('div');
            ranks.className = 'overlap-ranks';
            ranges.forEach(function (range) {
                const rank = track.ranks[range.key];
                const tag = document.createElement('span');
                tag.className = 'overlap-rank' + (rank ? '' : ' missing');
                tag.textContent = rank ? range.shortLabel + ' #' + rank : range.shortLabel + ' —';
                tag.title = range.label + (rank ? ' rank ' + rank : ': not in top 50');
                ranks.appendChild(tag);
            });
            row.appendChild(ranks);
            overlapTrackList.appendChild(row);
        });
    }

    function appendEmpty(container, message) {
        const empty = document.createElement('p');
        empty.className = 'overlap-empty';
        empty.textContent = message;
        container.appendChild(empty);
    }

    function getRange(key) {
        return ranges.find(function (range) { return range.key === key; }) || ranges[0];
    }

    function rankWidth(rank) {
        return Math.max(3, ((51 - rank) / 50) * 100) + '%';
    }

    function bestRank(entry) {
        const values = ranges
            .map(function (range) { return entry.ranks[range.key]; })
            .filter(Boolean);
        return values.length ? Math.min.apply(null, values) : 51;
    }

    function formatDate(dateString) {
        return new Date(dateString + 'T00:00:00Z').toLocaleDateString(undefined, {
            month: 'short',
            day: 'numeric',
            timeZone: 'UTC'
        });
    }
});
