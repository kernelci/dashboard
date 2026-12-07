poetry run python3 manage.py makemigrations kernelCI_cache
poetry run python3 manage.py migrate kernelCI_cache --database=notifications --fake-initial \
  || echo "ERROR: notifications sqlite migrate failed; notification jobs will fail until it is fixed" >&2
poetry run python3 manage.py migrate --database=cache
