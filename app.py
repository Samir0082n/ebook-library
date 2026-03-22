import os
import uuid
import random
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, abort, jsonify, \
    send_file
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import magic
from sqlalchemy import func, or_, inspect

from config import Config
from models import db, User, Book, Category, Tag, Rating, ReadingProgress, favorites

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Требуется авторизация'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.context_processor
def inject_globals():
    categories = Category.query.all()
    return dict(categories=categories, current_year=datetime.now().year)


def check_db_schema():
    with app.app_context():
        inspector = inspect(db.engine)
        try:
            columns = [col['name'] for col in inspector.get_columns('users')]
            return 'avatar' in columns
        except:
            return False


def init_db():
    with app.app_context():
        if not check_db_schema():
            print("Обновление структуры базы данных...")
            db.drop_all()

        db.create_all()

        if not Category.query.first():
            default_cats = [
                ('Фантастика', '#2980B9', '🚀'),
                ('Детективы', '#8E44AD', '🕵️'),
                ('Научная литература', '#2980B9', '🔬'),
                ('Программирование', '#2980B9', '💻'),
                ('Романы', '#8E44AD', '💕'),
                ('История', '#2980B9', '🏛️'),
                ('Бизнес', '#2980B9', '💼'),
                ('Психология', '#8E44AD', '🧠'),
                ('Учебники', '#2980B9', '📚'),
                ('Научные статьи', '#2980B9', '📄')
            ]
            for name, color, icon in default_cats:
                db.session.add(Category(name=name, color=color, icon=icon))
            print("Категории созданы")

        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@library.local',
                password_hash=generate_password_hash('admin123'),
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
            print("Админ создан: admin / admin123")


init_db()


def allowed_file(filename, allowed_extensions):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions


def get_unique_filename(filename):
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else 'bin'
    return f"{uuid.uuid4().hex}.{ext}"


# API Routes
@app.route('/api/book/<int:id>/favorite', methods=['POST'])
@login_required
def toggle_favorite(id):
    book = Book.query.get_or_404(id)
    if book.is_favorite(current_user):
        current_user.favorites.remove(book)
        db.session.commit()
        return jsonify({'status': 'removed', 'count': book.favorited_by.count()})
    else:
        current_user.favorites.append(book)
        db.session.commit()
        return jsonify({'status': 'added', 'count': book.favorited_by.count()})


@app.route('/api/book/<int:id>/rate', methods=['POST'])
@login_required
def rate_book(id):
    book = Book.query.get_or_404(id)
    data = request.get_json()
    value = data.get('rating')
    review = data.get('review', '')

    if not 1 <= value <= 5:
        return jsonify({'error': 'Invalid rating'}), 400

    rating = Rating.query.filter_by(user_id=current_user.id, book_id=id).first()
    if rating:
        rating.value = value
        rating.review = review
    else:
        rating = Rating(value=value, review=review, user_id=current_user.id, book_id=id)
        db.session.add(rating)

    db.session.commit()
    return jsonify({
        'avg_rating': book.get_rating(),
        'count': book.get_rating_count()
    })


# Предпросмотр книги для админа
@app.route('/admin/preview/<int:id>')
@login_required
def preview_book(id):
    if not current_user.is_admin:
        abort(403)

    book = Book.query.get_or_404(id)
    file_path = os.path.join(Config.UPLOAD_FOLDER_BOOKS, book.filename)

    if not os.path.exists(file_path):
        abort(404)

    # Для PDF показываем встроенный просмотр, для других - скачивание
    file_ext = book.filename.rsplit('.', 1)[1].lower() if '.' in book.filename else ''

    if file_ext == 'pdf':
        return render_template('admin/preview.html', book=book, file_type='pdf')
    else:
        # Для не-PDF файлов просто отдаем файл
        return send_file(file_path, as_attachment=False)


@app.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    category = request.args.get('category', type=int)
    search = request.args.get('q', '')
    sort = request.args.get('sort', 'newest')

    query = Book.query.filter_by(status='approved')

    if category:
        query = query.filter_by(category_id=category)
    if search:
        query = query.filter(or_(
            Book.title.ilike(f'%{search}%'),
            Book.author_name.ilike(f'%{search}%')
        ))

    if sort == 'popular':
        query = query.order_by(Book.downloads_count.desc())
    elif sort == 'rated':
        query = query.outerjoin(Rating).group_by(Book.id).order_by(func.avg(Rating.value).desc())
    else:
        query = query.order_by(Book.approved_at.desc())

    books = query.paginate(page=page, per_page=12, error_out=False)
    featured = Book.query.filter_by(status='approved', featured=True).limit(5).all()

    return render_template('index.html', books=books, featured=featured,
                           current_category=category, search_query=search, sort=sort)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user, remember=request.form.get('remember') == 'on')
            user.last_seen = datetime.utcnow()
            db.session.commit()
            flash('Добро пожаловать, ' + user.username + '!', 'success')
            return redirect(request.args.get('next') or url_for('index'))
        else:
            flash('Неверные учетные данные', 'danger')

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        if User.query.filter_by(username=username).first():
            flash('Имя пользователя занято', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('Email уже используется', 'danger')
            return redirect(url_for('register'))

        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()

        flash('Аккаунт создан! Войдите в систему', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        title = request.form.get('title')
        author_name = request.form.get('author_name')
        description = request.form.get('description')
        category_id = request.form.get('category', type=int)
        tags_list = request.form.get('tags', '').split(',')

        if 'book_file' not in request.files:
            flash('Файл не выбран', 'danger')
            return redirect(request.url)

        book_file = request.files['book_file']
        if book_file.filename == '':
            flash('Файл не выбран', 'danger')
            return redirect(request.url)

        if not allowed_file(book_file.filename, Config.ALLOWED_BOOK_EXTENSIONS):
            flash('Недопустимый формат файла', 'danger')
            return redirect(request.url)

        mime = magic.from_buffer(book_file.read(1024), mime=True)
        book_file.seek(0)

        unique_filename = get_unique_filename(secure_filename(book_file.filename))
        book_path = os.path.join(Config.UPLOAD_FOLDER_BOOKS, unique_filename)
        book_file.save(book_path)

        cover_filename = None
        if 'cover' in request.files:
            cover = request.files['cover']
            if cover and cover.filename != '' and allowed_file(cover.filename, Config.ALLOWED_IMAGE_EXTENSIONS):
                cover_filename = get_unique_filename(secure_filename(cover.filename))
                cover.save(os.path.join(Config.UPLOAD_FOLDER_COVERS, cover_filename))

        book = Book(
            title=title,
            author_name=author_name,
            description=description,
            short_desc=description[:200] + '...' if len(description) > 200 else description,
            filename=unique_filename,
            original_filename=book_file.filename,
            cover_filename=cover_filename,
            file_size=os.path.getsize(book_path),
            file_type=mime,
            user_id=current_user.id,
            category_id=category_id,
            status='pending'
        )

        for tag_name in tags_list:
            tag_name = tag_name.strip().lower()
            if tag_name:
                tag = Tag.query.filter_by(name=tag_name).first()
                if not tag:
                    tag = Tag(name=tag_name, color='#2980B9')
                    db.session.add(tag)
                book.tags.append(tag)

        db.session.add(book)
        db.session.commit()

        flash('Книга загружена и отправлена на модерацию', 'success')
        return redirect(url_for('my_books'))

    return render_template('upload.html')


@app.route('/book/<int:id>')
def book_detail(id):
    book = Book.query.get_or_404(id)
    if book.status != 'approved' and (not current_user.is_authenticated or
                                      (current_user.id != book.user_id and not current_user.is_admin)):
        abort(404)

    book.views_count += 1
    db.session.commit()

    related = Book.query.filter(
        Book.category_id == book.category_id,
        Book.id != book.id,
        Book.status == 'approved'
    ).limit(4).all()

    user_rating = None
    if current_user.is_authenticated:
        user_rating = Rating.query.filter_by(user_id=current_user.id, book_id=id).first()

    return render_template('book_detail.html', book=book, related=related, user_rating=user_rating)


@app.route('/download/<int:id>')
def download_book(id):
    book = Book.query.get_or_404(id)
    if book.status != 'approved':
        abort(404)

    book.downloads_count += 1
    db.session.commit()

    return send_from_directory(
        Config.UPLOAD_FOLDER_BOOKS,
        book.filename,
        as_attachment=True,
        download_name=book.original_filename
    )


@app.route('/my-books')
@login_required
def my_books():
    books = Book.query.filter_by(user_id=current_user.id).order_by(Book.uploaded_at.desc()).all()
    favorites_list = current_user.favorites.all()
    return render_template('my_books.html', books=books, favorites=favorites_list)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('До свидания!', 'info')
    return redirect(url_for('index'))


@app.route('/admin')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        abort(403)

    stats = {
        'total_books': Book.query.count(),
        'pending': Book.query.filter_by(status='pending').count(),
        'approved': Book.query.filter_by(status='approved').count(),
        'total_users': User.query.count(),
        'total_downloads': db.session.query(func.sum(Book.downloads_count)).scalar() or 0,
        'today_uploads': Book.query.filter(
            func.date(Book.uploaded_at) == datetime.now().date()
        ).count()
    }

    recent_books = Book.query.order_by(Book.uploaded_at.desc()).limit(10).all()
    top_books = Book.query.order_by(Book.downloads_count.desc()).limit(10).all()

    return render_template('admin/dashboard.html', stats=stats, recent=recent_books, top=top_books)


@app.route('/admin/moderation')
@login_required
def admin_moderation():
    if not current_user.is_admin:
        abort(403)

    status = request.args.get('status', 'pending')
    page = request.args.get('page', 1, type=int)

    query = Book.query.order_by(Book.uploaded_at.desc())
    if status != 'all':
        query = query.filter_by(status=status)

    books = query.paginate(page=page, per_page=12, error_out=False)
    return render_template('admin/moderation.html', books=books, current_filter=status)


@app.route('/admin/book/<int:id>/<action>', methods=['POST'])
@login_required
def admin_moderate_book(id, action):
    if not current_user.is_admin:
        abort(403)

    book = Book.query.get_or_404(id)
    comment = request.form.get('comment', '')

    if action == 'approve':
        book.status = 'approved'
        book.approved_at = datetime.utcnow()
        book.approved_by = current_user.id
        flash(f'Книга "{book.title}" одобрена', 'success')
    elif action == 'reject':
        book.status = 'rejected'
        book.admin_comment = comment
        flash(f'Книга "{book.title}" отклонена', 'warning')
    elif action == 'feature':
        book.featured = not book.featured
        flash('Статус избранного обновлен', 'info')
        db.session.commit()
        return redirect(url_for('book_detail', id=id))
    elif action == 'delete':
        try:
            os.remove(os.path.join(Config.UPLOAD_FOLDER_BOOKS, book.filename))
            if book.cover_filename:
                os.remove(os.path.join(Config.UPLOAD_FOLDER_COVERS, book.cover_filename))
        except:
            pass
        db.session.delete(book)
        db.session.commit()
        flash('Книга удалена', 'info')
        return redirect(url_for('admin_moderation') if request.args.get('from') != 'detail' else url_for('index'))

    db.session.commit()
    return redirect(url_for('admin_moderation'))


if __name__ == '__main__':
    Config.init_app(app)
    app.run(debug=True, host='0.0.0.0', port=5000)