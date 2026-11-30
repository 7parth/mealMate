# MealMate – Voice-first food ordering assistant

A voice-first food ordering assistant for India. Speak in Marathi, Hindi or English, compare SIMULATED Swiggy/Zomato final prices, and place a demo order.

> **All restaurants, dishes and prices are simulated. No real order or payment takes place.**

## Start in one command

```bash
docker compose up --build
```

Then open **http://localhost:3000**

No `.env` file or API keys required. The app works fully in offline mode.

## Optional keys (AI features)

Create a `.env` file (see `.env.example`) with:

```
GROQ_API_KEY=your_key_here        # Groq Whisper STT + LLM intent
SARVAM_API_KEY=your_key_here      # Sarvam Bulbul TTS
```

Without keys the app uses browser Web Speech API and rule-based intent parsing.

## Dev (without Docker)

```bash
# Backend
cd backend && npm install && npm start

# Frontend (separate terminal)
cd frontend && npm install && npm run dev
```

## Stack

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS
- **Backend**: Node 20 + Express (ES modules)
- **Fonts**: Playfair Display + Inter (bundled, no CDN)
- **Data**: Mock JSON in `data/`
