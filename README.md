# SHASHIN — AI Photography Coach

\<p align="center">
&#x20; \<strong>See. Shoot. Understand. Improve.\</strong>
\</p>

\<p align="center">
&#x20; An AI-powered photography learning platform that helps photographers understand their images, improve their skills, and make every frame better.
\</p>

\<p align="center">
&#x20; \<a href="[https://shashin-jet.vercel.app](https://shashin-jet.vercel.app)">Live Application\</a> •
&#x20; \<a href="[https://shashin-backend.onrender.com](https://shashin-backend.onrender.com)">Backend API\</a> •
&#x20; \<a href="#features">Features\</a> •
&#x20; \<a href="#getting-started">Getting Started\</a>
\</p>

---

## About SHASHIN

SHASHIN is an AI-powered photography coach designed to help photographers learn through the photographs they take.

Instead of simply capturing an image and moving on, SHASHIN helps users understand the technical and creative decisions behind each photograph.

Upload a photograph, explore its technical characteristics, understand its strengths and weaknesses, and learn how to improve your next shot.

**Learn → Shoot → Analyze → Understand → Practice → Improve**

## Features

### AI Photo Analysis

- Analyze uploaded photographs.
- Examine image characteristics and technical information.
- Evaluate exposure, brightness, contrast, saturation, sharpness, and other image metrics.
- Receive photography insights and improvement suggestions.

### Ask SHASHIN

- An AI-powered photography assistant.
- Ask questions about photography techniques and concepts.
- Get guidance on camera settings, composition, exposure, and photography fundamentals.

### Photography Learning

- Learn photography concepts and techniques.
- Understand camera settings and their impact on images.
- Develop practical photography knowledge.

### Authentication

- User registration and login.
- Secure password hashing.
- Session-based authentication.
- CSRF protection.

### Personal Photography Experience

- A photography-focused dashboard.
- A clean and cinematic interface.
- Dark and light theme support.

## Technology Stack

| Layer               | Technologies                                                      |
| ------------------- | ----------------------------------------------------------------- |
| Frontend            | Next.js, React, TypeScript                                        |
| Styling             | Tailwind CSS                                                      |
| Backend             | Python, FastAPI                                                   |
| Database            | MongoDB Atlas                                                     |
| AI                  | Google Gemini                                                     |
| Image Processing    | Pillow, NumPy, OpenCV-compatible image workflows, ExifRead, rawpy |
| Authentication      | Argon2, secure session cookies                                    |
| Frontend Deployment | Vercel                                                            |
| Backend Deployment  | Render                                                            |

## Architecture

```text
                 SHASHIN
                    |
          +---------+---------+
          |                   |
      Frontend             Backend
       Next.js              FastAPI
          |                   |
       Vercel          +------+------+
                       |      |      |
                    MongoDB Gemini Image
                     Atlas   AI   Processing
```

## Live Deployment

| Service        | Platform      | Status     |
| -------------- | ------------- | ---------- |
| Frontend       | Vercel        | Deployed   |
| Backend API    | Render        | Deployed   |
| Database       | MongoDB Atlas | Configured |
| AI Integration | Google Gemini | Configured |

- **Application:** [https://shashin-jet.vercel.app](https://shashin-jet.vercel.app)
- **Backend:** [https://shashin-backend.onrender.com](https://shashin-backend.onrender.com)

## Getting Started

### Prerequisites

- Python 3.10.11
- Node.js and npm
- MongoDB Atlas account
- Google Gemini API key

### 1. Clone the repository

```bash
git clone https://github.com/shashi1226/SHASHIN.git
cd SHASHIN
```

### 2. Backend Setup

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file inside the backend directory:

```env
APP_ENV=development
COOKIE_SECURE=false

MONGODB_URI=your_mongodb_connection_string
MONGODB_DATABASE=shashin_db

GEMINI_API_KEY=your_gemini_api_key
FRONTEND_ORIGINS=http://localhost:3000
```

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend runs at:

`http://localhost:8000`

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
```

Create a `.env.local` file:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Frontend runs at:

`http://localhost:3000`

## Testing

### Backend

From the backend directory:

```bash
pytest -q
```

### Frontend

From the frontend directory:

```bash
npm run lint
npm run build
```

## Environment Configuration

Never commit API keys, database credentials, session secrets, or other sensitive environment variables.

Use `.env` and `.env.local` for local development. Configure production environment variables through the respective hosting dashboards.

## Deployment

SHASHIN uses:

- **Vercel** for the Next.js frontend.
- **Render** for the FastAPI backend.
- **MongoDB Atlas** for database services.
- **Google Gemini** for AI-powered photography assistance.

Production configuration and deployment notes are available in:

`backend/PRODUCTION_DEPLOYMENT.md`

**Storage note:** The current Render Free instance does not provide persistent disks. Durable storage for original uploaded photographs needs to be configured before relying on production photo uploads.

## Project Vision

SHASHIN aims to make photography learning more practical, accessible, and personal.

The goal is not just to tell photographers whether an image is good or bad, but to help them understand why it looks the way it does and what they can do differently next time.

**Every photograph is an opportunity to learn.**

---

\<p align="center">   Made with passion for photography.   \<br/>   \<strong>SHASHIN — See. Shoot. Improve.\</strong> \</p>
