@echo off
echo Iniciando B&L Barbershop...
echo Primeira vez: python -m pip install -r requirements.txt
rem Senha do painel administrativo (voce tambem pode usar ADMIN_SENHA no ambiente).
if not defined ADMIN_SENHA set ADMIN_SENHA=Bruno
python app.py
pause
