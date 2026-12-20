"""Entry point for Vercel: it looks for a Flask instance named app in index.py."""
from run import app  # noqa: F401
@app.get("/")
def root():
    return {"status": "running", "website": "https://event-aggregator-nu.vercel.app"}