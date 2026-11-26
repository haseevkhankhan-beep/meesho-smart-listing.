# Meesho AI Listing Studio — Cloud-ready starter

## What this starter does
- Email/password registration and login
- Same account can be used from phone and computer after deployment to one public HTTPS URL
- User-specific listing records in a database
- Product photo upload and AI vision-based listing suggestions through the OpenAI API
- Responsive mobile/desktop dashboard

## Run locally
1. Install Python 3.11+
2. Extract this ZIP and open a terminal in the folder.
3. Create and activate a virtual environment:
   - Windows: `py -m venv .venv` then `.venv\\Scripts\\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Install: `pip install -r requirements.txt`
5. Set environment variables (never paste API keys into the website or chat):
   - Windows PowerShell: `$env:OPENAI_API_KEY="your-key"` and `$env:SECRET_KEY="a-long-random-secret"`
   - macOS/Linux: `export OPENAI_API_KEY="your-key"` and `export SECRET_KEY="a-long-random-secret"`
6. Start: `python app.py`
7. Visit `http://127.0.0.1:5000`

## Put it online for both devices
Deploy this app to a Python-capable hosting service with:
- HTTPS enabled
- A persistent disk for `static/uploads` and `studio.db`, OR preferably managed PostgreSQL plus private object storage
- Environment variables `OPENAI_API_KEY`, `SECRET_KEY`, and optionally `OPENAI_MODEL`
- Start command: `gunicorn app:app`
- Install dependencies from requirements.txt

After deployment, open the same HTTPS address on both devices and log in with the same email/password. On Android, use browser menu > Add to Home screen if supported.

## Important before real use
- This is a starter prototype, not a finished secure commercial service.
- Restrict account creation before public launch, add CSRF protection, email verification, password reset, rate limits, image size/type scanning, backups, and privacy/retention controls.
- Use persistent storage. Temporary hosting filesystems can erase uploads and SQLite data on restart/redeploy.
- The OpenAI API key belongs only in the hosting provider's secret/environment settings. Do not share it in chat or put it in browser JavaScript. API usage may incur separate charges.
- AI image analysis can guess wrong. Verify category, fabric, exact colour, size, brand, quantity, material, claims and every listing field before publishing.
- Background removal/photo editing from the previous starter can be integrated next; this cloud starter focuses on shared login, cloud-saved listings and photo-to-listing AI.
- No automatic Meesho publishing is included. Upload/publishing requires a supported, authorized Meesho integration/API; check current seller terms and available integrations first.
