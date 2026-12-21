@echo off
cd /d "%~dp0..\.."
python manage.py makemigrations --settings=config.settings.dev
python manage.py migrate --settings=config.settings.dev
pause
