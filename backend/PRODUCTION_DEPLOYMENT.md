# SHASHIN backend production settings (Vercel + Render)

Set these variables in the Render service environment. Do not commit secret values.

Required:
- `APP_ENV=production`
- `COOKIE_SECURE=true`
- `COOKIE_SAMESITE=none` (required for the initial cross-site Vercel/Render subdomains)
- `FRONTEND_ORIGINS=https://<your-project>.vercel.app` (exact origin, no trailing slash)
- `MONGODB_URI=<Atlas connection string>`
- `MONGODB_DATABASE=shashin_db` (or the existing configured database name)
- `GEMINI_API_KEY=<Gemini API key>`

Security and capacity limits (defaults shown; tune to the Render disk and actual camera files):
- `MAX_UPLOAD_SIZE_BYTES=52428800` (50 MiB per image)
- `MAX_STORAGE_BYTES=2147483648` (2 GiB total successful originals)
- `MAX_IMAGE_PIXELS=40000000` (40 megapixels)
- `MAX_AI_REQUEST_BYTES=65536` (64 KiB request body)
- `AI_RATE_LIMIT_REQUESTS=10`
- `AI_RATE_LIMIT_WINDOW_SECONDS=60`

## Render persistent disk

The application stores successful original uploads in `UPLOAD_DIR`, derived from
`Path(__file__).resolve().parent.parent / "uploads"`. The backend startup log prints
the exact resolved upload directory. Configure the Render persistent disk mount
path to match that exact directory for the deployed checkout/root-directory setup.
The disk must be at least as large as `MAX_STORAGE_BYTES`, with additional headroom
for filesystem overhead and deployment operations. Do not mount a disk over the
application source tree; mount only the upload directory.

Successful uploads remain on disk after analysis. Incomplete uploads, failed image
validation, and failed processing are removed. Back up the persistent disk separately;
a persistent disk is not itself a backup.

## Browser cookie note

The initial Vercel and Render free subdomains are cross-site. `SameSite=None` and
`Secure` are required for browser cookies to be sent cross-site. The frontend receives
the non-authenticating CSRF token in the auth response and `/api/v1/auth/me`, keeps it
in memory, and sends it in `X-CSRF-Token`. The token is deterministically derived from
the high-entropy session token, while only its hash is stored in MongoDB; this keeps
the token stable across browser tabs without exposing the session token. The HttpOnly
session cookie is never exposed to JavaScript. Some browsers or privacy settings may block third-party cookies
even with `SameSite=None`; test Chrome, Firefox and Safari. A shared custom domain
(e.g. `app.example.com` and `api.example.com`) is the recommended long-term mitigation.
