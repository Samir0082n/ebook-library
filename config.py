import os


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'

    # Автоматическое определение БД: PostgreSQL для Vercel, SQLite для локальной разработки
    DATABASE_URL = os.environ.get('DATABASE_URL')
    if DATABASE_URL:
        # Vercel/Supabase используют postgres://, SQLAlchemy требует postgresql://
        SQLALCHEMY_DATABASE_URI = DATABASE_URL.replace('postgres://', 'postgresql://').replace('postgres://',
                                                                                               'postgresql://')
    else:
        # Локальная разработка
        SQLALCHEMY_DATABASE_URI = 'sqlite:///library.db'

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}  # Для стабильности PostgreSQL

    UPLOAD_FOLDER_BOOKS = 'static/uploads/books'
    UPLOAD_FOLDER_COVERS = 'static/uploads/covers'
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500MB

    ALLOWED_BOOK_EXTENSIONS = {'pdf', 'epub', 'txt', 'doc', 'docx', 'fb2', 'mobi'}
    ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'}

    @staticmethod
    def init_app(app):
        os.makedirs(Config.UPLOAD_FOLDER_BOOKS, exist_ok=True)
        os.makedirs(Config.UPLOAD_FOLDER_COVERS, exist_ok=True)