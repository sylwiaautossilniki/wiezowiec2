# Środowisko testów: atrapa magazynu, atrapa tożsamości (bez pulpitu), zamrożony „teraz”.
import os

os.environ.setdefault("ENV", "test")
os.environ.setdefault("STORE", "pamiec")
os.environ.setdefault("DEV_OPERATOR", '{"pid":"test","label":"Test","roles":["vibecoder"]}')
os.environ.setdefault("TELEFONISTKI_TERAZ", "2026-08-21 16:00")
