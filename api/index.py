import sys
from pathlib import Path

# Добавляем родительскую директорию в путь Python
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import app as application

# Vercel ищет переменную 'app'
app = application