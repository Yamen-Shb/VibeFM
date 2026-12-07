document.addEventListener('DOMContentLoaded', function() {
    const buttons = document.querySelectorAll('.tab-button');
    const artistsList = document.getElementById('artists-list');

    buttons.forEach(button => {
        button.addEventListener('click', function() {
            const timeRange = this.getAttribute('data-time-range');
            buttons.forEach(btn => btn.classList.remove('active'));
            this.classList.add('active');

            fetch(`/top-artists/${timeRange}`)
                .then(response => {
                    if (!response.ok) throw new Error('Could not load top artists');
                    return response.json();
                })
                .then(data => {
                    if (!Array.isArray(data)) throw new Error('Unexpected top artists response');
                    artistsList.innerHTML = '';
                    if (data.length === 0) {
                        artistsList.textContent = 'No top artists found for this time range.';
                        return;
                    }
                    data.forEach((artist, index) => {
                        const artistElement = document.createElement('div');
                        artistElement.className = 'artist-item';

                        const imageContainer = document.createElement('div');
                        imageContainer.className = 'artist-image-container';

                        const artistIndex = document.createElement('div');
                        artistIndex.className = 'artist-index';
                        artistIndex.textContent = index + 1;

                        imageContainer.appendChild(artistIndex);
                        if (artist.image) {
                            const artistImage = document.createElement('img');
                            artistImage.className = 'artist-image';
                            artistImage.src = artist.image;
                            imageContainer.appendChild(artistImage);
                        }

                        const artistInfo = document.createElement('div');
                        artistInfo.textContent = artist.name;

                        artistElement.appendChild(imageContainer);
                        artistElement.appendChild(artistInfo);

                        artistsList.appendChild(artistElement);
                    });
                })
                .catch(() => {
                    artistsList.textContent = 'Could not load top artists. Please log in again and retry.';
                });
        });
    });

    buttons[0].click();
});