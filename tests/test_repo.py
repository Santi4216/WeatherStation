"""Repository hygiene checks: language, personal data and leaked credentials."""
import os
import re
import unittest

import support  # noqa: F401

ROOT = support.ROOT
TEXT_EXTENSIONS = ('.py', '.ino', '.h', '.md', '.txt', '.cpp')
SKIP_DIRS = {'.git', '__pycache__', 'exports', '.venv'}
# Names of the team members legitimately contain accents.
ALLOWED_NAMES = ('García Suárez', 'Rubiano Garzón')


def repo_text_files():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith(TEXT_EXTENSIONS) or name in ('LICENSE', '.gitignore'):
                path = os.path.join(folder, name)
                with open(path, encoding='utf-8') as f:
                    yield os.path.relpath(path, ROOT), f.read()


class RepoTests(unittest.TestCase):
    def test_no_spanish_left_in_code_or_docs(self):
        spanish = re.compile(r'[áéíóúñ¿¡]')
        words = re.compile(r'\b(estaci[oó]n|meteorol[oó]gica|temperatura|velocidad|intensidad|'
                           r'datos|lectura|conexi[oó]n|ventana|limpiar|exportar|asignatura|'
                           r'docente|integrantes|contrase[nñ]a|bienvenido|sin datos)\b', re.I)
        for path, text in repo_text_files():
            if path.startswith('tests' + os.sep):
                continue  # tests may quote the Spanish terms they forbid
            for name in ALLOWED_NAMES:
                text = text.replace(name, '')
            for number, line in enumerate(text.splitlines(), 1):
                self.assertIsNone(spanish.search(line), f"{path}:{number}: {line.strip()}")
                self.assertIsNone(words.search(line), f"{path}:{number}: {line.strip()}")

    def test_no_student_codes_or_institutional_emails(self):
        pattern = re.compile(r'@unimilitar|est\.[a-z.]+@|\b7\d{6}\b', re.I)
        for path, text in repo_text_files():
            if path == os.path.join('tests', 'test_repo.py'):
                continue
            self.assertIsNone(pattern.search(text), path)

    def test_no_wifi_credentials_in_the_tree(self):
        for path, text in repo_text_files():
            if path == os.path.join('tests', 'test_repo.py'):
                continue
            # Credentials must come from secrets.h, never be written as literals.
            self.assertIsNone(re.search(r'WiFi\.begin\(\s*"', text), path)
            self.assertIsNone(re.search(r'(?i)\b(ssid|password)\s*=\s*"(?!YOUR_|\s*")', text), path)

    def test_license_names_the_author_and_contributors(self):
        with open(os.path.join(ROOT, 'LICENSE'), encoding='utf-8') as f:
            first_lines = f.read()[:200]
        self.assertIn('Copyright (c) 2026 David Santiago García Suárez and contributors', first_lines)

    def test_readme_links_point_to_existing_files(self):
        with open(os.path.join(ROOT, 'README.md'), encoding='utf-8') as f:
            readme = f.read()
        for target in re.findall(r'\]\(([^)#\s]+)\)', readme) + re.findall(r'src="([^"]+)"', readme):
            if target.startswith(('http://', 'https://')):
                continue
            self.assertTrue(os.path.exists(os.path.join(ROOT, target)), f"README links to {target}")

    def test_requirements_file_lists_the_dependencies(self):
        with open(os.path.join(ROOT, 'requirements.txt'), encoding='utf-8') as f:
            text = f.read().lower()
        for package in ('pyqt5', 'pyqtgraph', 'numpy', 'requests'):
            self.assertIn(package, text)


if __name__ == '__main__':
    unittest.main()
