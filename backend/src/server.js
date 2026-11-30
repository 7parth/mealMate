import express from 'express';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';
import { existsSync, mkdirSync } from 'fs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const PORT = process.env.PORT ?? 3000;
const PUBLIC_DIR = join(__dirname, '..', 'public');
const STORAGE_DIR = join(__dirname, '..', '..', 'app', 'storage');

// Ensure storage dir exists
try {
  if (!existsSync(STORAGE_DIR)) {
    mkdirSync(STORAGE_DIR, { recursive: true });
  }
} catch (_) {
  // Non-fatal – storage may not be needed at boot
}

const app = express();
app.use(express.json());

// ── Health ─────────────────────────────────────────────────────────────────
app.get('/api/health', (_req, res) => {
  res.json({
    ok: true,
    keys: {
      groq: Boolean(process.env.GROQ_API_KEY),
      sarvam: Boolean(process.env.SARVAM_API_KEY),
    },
  });
});

// ── Chat stub ──────────────────────────────────────────────────────────────
app.post('/api/chat', (_req, res) => {
  res.json({
    reply: 'Stub',
    intent: null,
    options: [],
    mode: 'offline',
  });
});

// ── Cart stub ──────────────────────────────────────────────────────────────
app.post('/api/cart', (_req, res) => {
  res.json({ cart: { items: [], total: 0 } });
});

// ── Order stub ─────────────────────────────────────────────────────────────
app.post('/api/order', (req, res) => {
  if (!req.body?.confirm) {
    return res.status(400).json({ error: 'confirm: true is required' });
  }
  const orderId = `DEMO-${Date.now()}`;
  res.json({ orderId, summary: { note: 'No real order or payment takes place.' } });
});

// ── TTS stub ───────────────────────────────────────────────────────────────
app.post('/api/tts', (_req, res) => {
  // 204 = use browser speechSynthesis
  res.sendStatus(204);
});

// ── Static frontend ────────────────────────────────────────────────────────
app.use(express.static(PUBLIC_DIR));

// SPA fallback: any non-/api GET returns index.html
app.get(/^(?!\/api).*$/, (_req, res) => {
  const indexPath = join(PUBLIC_DIR, 'index.html');
  if (existsSync(indexPath)) {
    res.sendFile(indexPath);
  } else {
    res.status(503).send('Frontend not built yet.');
  }
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`MealMate backend listening on http://0.0.0.0:${PORT}`);
  console.log(`  GROQ key:   ${process.env.GROQ_API_KEY ? 'set' : 'not set'}`);
  console.log(`  SARVAM key: ${process.env.SARVAM_API_KEY ? 'set' : 'not set'}`);
});
