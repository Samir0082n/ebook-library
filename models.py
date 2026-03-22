from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
import random

db = SQLAlchemy()

# Таблица связи многие-ко-многим для избранного
favorites = db.Table('favorites',
                     db.Column('user_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
                     db.Column('book_id', db.Integer, db.ForeignKey('books.id'), primary_key=True)
                     )

# Таблица связи книг и тегов
book_tags = db.Table('book_tags',
                     db.Column('book_id', db.Integer, db.ForeignKey('books.id'), primary_key=True),
                     db.Column('tag_id', db.Integer, db.ForeignKey('tags.id'), primary_key=True)
                     )


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(300), nullable=False)
    avatar = db.Column(db.String(200), default='default_avatar.png')
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    theme = db.Column(db.String(10), default='dark')  # dark/light

    # Связи
    books = db.relationship('Book', foreign_keys='Book.user_id', backref='author', lazy=True)
    approved_books = db.relationship('Book', foreign_keys='Book.approved_by', backref='moderator', lazy=True)
    favorites = db.relationship('Book', secondary=favorites, lazy='dynamic',
                                backref=db.backref('favorited_by', lazy='dynamic'))
    ratings = db.relationship('Rating', backref='user', lazy=True)

    def get_stats(self):
        return {
            'uploaded': len(self.books),
            'approved': len([b for b in self.books if b.status == 'approved']),
            'favorites': self.favorites.count()
        }


class Category(db.Model):
    __tablename__ = 'categories'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    color = db.Column(db.String(7), default='#6366f1')  # HEX цвет
    icon = db.Column(db.String(50), default='📚')

    books = db.relationship('Book', backref='category', lazy=True)


class Tag(db.Model):
    __tablename__ = 'tags'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)
    color = db.Column(db.String(7), default='#8b5cf6')


class Book(db.Model):
    __tablename__ = 'books'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    author_name = db.Column(db.String(100), nullable=False, index=True)
    description = db.Column(db.Text)
    short_desc = db.Column(db.String(200))  # Для превью

    # Файлы
    filename = db.Column(db.String(300), nullable=False)
    original_filename = db.Column(db.String(300))
    cover_filename = db.Column(db.String(300))
    file_size = db.Column(db.Integer)
    file_type = db.Column(db.String(50))
    pages = db.Column(db.Integer, default=0)  # Количество страниц

    # Статус и модерация
    status = db.Column(db.String(20), default='pending', index=True)
    admin_comment = db.Column(db.Text)
    featured = db.Column(db.Boolean, default=False)  # Избранное админом

    # Метаданные
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    downloads_count = db.Column(db.Integer, default=0)
    views_count = db.Column(db.Integer, default=0)

    # Внешние ключи
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=True)

    # Связи
    tags = db.relationship('Tag', secondary=book_tags, lazy='dynamic', backref=db.backref('books', lazy=True))
    ratings_list = db.relationship('Rating', backref='book', lazy=True, cascade='all, delete-orphan')

    def get_rating(self):
        if not self.ratings_list:
            return 0
        return round(sum(r.value for r in self.ratings_list) / len(self.ratings_list), 1)

    def get_rating_count(self):
        return len(self.ratings_list)

    def get_file_size_mb(self):
        if self.file_size:
            return round(self.file_size / (1024 * 1024), 2)
        return 0

    def is_favorite(self, user):
        if not user.is_authenticated:
            return False
        return self.favorited_by.filter_by(id=user.id).first() is not None


class Rating(db.Model):
    __tablename__ = 'ratings'

    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.Integer, nullable=False)  # 1-5
    review = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)

    __table_args__ = (db.UniqueConstraint('user_id', 'book_id', name='unique_user_book_rating'),)


class ReadingProgress(db.Model):
    __tablename__ = 'reading_progress'

    id = db.Column(db.Integer, primary_key=True)
    current_page = db.Column(db.Integer, default=0)
    percent = db.Column(db.Integer, default=0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)

    __table_args__ = (db.UniqueConstraint('user_id', 'book_id', name='unique_user_book_progress'),)