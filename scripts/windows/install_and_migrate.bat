@echo off
echo Installing all required packages into virtual environment...
cd /d "%~dp0..\.."

.venv\Scripts\pip.exe install django-jazzmin whitenoise django-csp Pillow requests django-storages django-mathfilters markdown django-ckeditor-5 psycopg2-binary django-recaptcha python-Levenshtein disposable-email-domains

echo.
echo Running migrations...
.venv\Scripts\python.exe manage.py makemigrations --settings=config.settings.dev
.venv\Scripts\python.exe manage.py migrate --settings=config.settings.dev

echo.
echo DONE! Bot and spam prevention system is now active!
pause
