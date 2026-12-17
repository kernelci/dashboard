#!/bin/sh
set -eu

poetry run python3 manage.py makemigrations kernelCI_cache
poetry run python3 manage.py migrate kernelCI_cache --database=notifications
poetry run python3 manage.py migrate --database=cache
