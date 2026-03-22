// Toast уведомления
class Toast {
    static container = null;

    static init() {
        if (!this.container) {
            this.container = document.createElement('div');
            this.container.className = 'toast-container';
            document.body.appendChild(this.container);
        }
    }

    static show(message, type = 'info', duration = 3000) {
        this.init();
        const toast = document.createElement('div');
        toast.className = `toast-custom toast-${type}`;

        const icons = {
            success: '✅',
            error: '❌',
            warning: '⚠️',
            info: 'ℹ️'
        };

        toast.innerHTML = `
            <span style="font-size: 1.2rem">${icons[type]}</span>
            <span style="color: white; font-weight: 500">${message}</span>
        `;

        this.container.appendChild(toast);

        setTimeout(() => {
            toast.style.animation = 'slideIn 0.3s ease-out reverse';
            setTimeout(() => toast.remove(), 300);
        }, duration);
    }
}

// Улучшенная загрузка файлов
class FileUploader {
    constructor(element) {
        this.zone = element;
        this.file = null;
        this.setup();
    }

    setup() {
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            this.zone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
            }, false);
        });

        ['dragenter', 'dragover'].forEach(eventName => {
            this.zone.addEventListener(eventName, () => {
                this.zone.classList.add('dragover');
            }, false);
        });

        ['dragleave', 'drop'].forEach(eventName => {
            this.zone.addEventListener(eventName, () => {
                this.zone.classList.remove('dragover');
            }, false);
        });

        this.zone.addEventListener('drop', (e) => {
            const files = e.dataTransfer.files;
            if (files.length) this.handleFile(files[0]);
        });

        this.zone.addEventListener('click', () => {
            const input = document.createElement('input');
            input.type = 'file';
            input.accept = '.pdf,.epub,.txt,.doc,.docx,.fb2,.mobi';
            input.onchange = (e) => this.handleFile(e.target.files[0]);
            input.click();
        });
    }

    handleFile(file) {
        this.file = file;

        // Создаем скрытый input для формы
        const hiddenInput = document.createElement('input');
        hiddenInput.type = 'file';
        hiddenInput.name = 'book_file';
        hiddenInput.style.display = 'none';

        const container = new DataTransfer();
        container.items.add(file);
        hiddenInput.files = container.files;

        // Удаляем старый скрытый инпут если есть
        const oldInput = this.zone.querySelector('input[name="book_file"]');
        if (oldInput) oldInput.remove();

        this.zone.appendChild(hiddenInput);

        // Обновляем UI
        this.zone.innerHTML = `
            <div class="text-center">
                <div class="mb-3" style="font-size: 3rem">📄</div>
                <h5 style="color: var(--text-bright)">${file.name}</h5>
                <p style="color: var(--text-muted)">${(file.size / 1024 / 1024).toFixed(2)} MB</p>
                <button type="button" class="btn btn-sm btn-outline-danger mt-2" onclick="event.stopPropagation(); location.reload()">Изменить файл</button>
            </div>
        `;

        // Восстанавливаем скрытый инпут после обновления HTML
        this.zone.appendChild(hiddenInput);
    }
}

// Рейтинг звездами
class StarRating {
    constructor(element, bookId, currentRating = 0) {
        this.element = element;
        this.bookId = bookId;
        this.currentRating = currentRating;
        this.render();
    }

    render() {
        this.element.innerHTML = '';
        for (let i = 1; i <= 5; i++) {
            const star = document.createElement('span');
            star.className = `star ${i <= this.currentRating ? 'active' : ''}`;
            star.innerHTML = '★';
            star.onclick = () => this.setRating(i);
            star.onmouseenter = () => this.highlight(i);
            star.onmouseleave = () => this.reset();
            this.element.appendChild(star);
        }
    }

    highlight(rating) {
        const stars = this.element.querySelectorAll('.star');
        stars.forEach((star, index) => {
            star.classList.toggle('active', index < rating);
        });
    }

    reset() {
        this.highlight(this.currentRating);
    }

    async setRating(rating) {
        this.currentRating = rating;
        this.render();

        try {
            const response = await fetch(`/api/book/${this.bookId}/rate`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({rating: rating, review: ''})
            });

            if (response.ok) {
                const data = await response.json();
                Toast.show(`Оценка сохранена! Средний: ${data.avg_rating}⭐`, 'success');

                const avgElement = document.getElementById('avg-rating');
                if (avgElement) avgElement.textContent = data.avg_rating;
            } else {
                Toast.show('Ошибка сохранения', 'error');
            }
        } catch (e) {
            Toast.show('Ошибка соединения', 'error');
        }
    }
}

// Избранное
async function toggleFavorite(bookId, button) {
    try {
        const response = await fetch(`/api/book/${bookId}/favorite`, {
            method: 'POST',
            headers: {'X-Requested-With': 'XMLHttpRequest'}
        });

        if (!response.ok) throw new Error('Network error');

        const data = await response.json();

        if (data.status === 'added') {
            button.classList.add('active');
            button.innerHTML = '❤️';
            Toast.show('Добавлено в избранное', 'success');
        } else {
            button.classList.remove('active');
            button.innerHTML = '🤍';
            Toast.show('Удалено из избранного', 'info');
        }

        const countElement = document.getElementById('fav-count');
        if (countElement) countElement.textContent = data.count;
    } catch (e) {
        Toast.show('Ошибка соединения', 'error');
    }
}

// Инициализация при загрузке
document.addEventListener('DOMContentLoaded', () => {
    // Инициализация загрузчика файлов
    const uploadZone = document.getElementById('upload-zone');
    if (uploadZone) {
        new FileUploader(uploadZone);
    }

    // Инициализация рейтингов
    document.querySelectorAll('.rating-stars').forEach(el => {
        const bookId = el.dataset.bookId;
        const currentRating = parseInt(el.dataset.current) || 0;
        new StarRating(el, bookId, currentRating);
    });

    // Анимация появления элементов
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    });

    document.querySelectorAll('.card, .stat-card').forEach(el => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(20px)';
        el.style.transition = 'opacity 0.6s, transform 0.6s';
        observer.observe(el);
    });
});