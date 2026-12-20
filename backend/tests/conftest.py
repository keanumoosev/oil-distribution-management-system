import os
import secrets

# The app refuses weak SECRET_KEYs at import time; give the test run a random strong one
# unless the caller already set a key.
os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))
