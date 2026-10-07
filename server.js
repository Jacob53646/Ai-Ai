/**
 * Novaton Services LLC — Quote Form Backend
 * ------------------------------------------
 * Receives quote requests from the website form,
 * validates them, stores them in leads.json,
 * and returns a success response.
 *
 * Optional: set EMAIL_* environment variables to also
 * receive an email notification (requires nodemailer — see README).
 */

const express = require('express');
const cors = require('cors');
const rateLimit = require('express-rate-limit');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

// Paths
const PUBLIC_DIR = path.join(__dirname, '..');          // serves index.html from parent
const LEADS_FILE = path.join(__dirname, 'leads.json');

// Ensure leads file exists
if (!fs.existsSync(LEADS_FILE)) {
  fs.writeFileSync(LEADS_FILE, '[]', 'utf8');
}

// Middleware
app.use(cors({ origin: true })); // allow local + future domain
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Rate limit: max 10 quote requests per IP per 15 minutes
const quoteLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: 10,
  message: { success: false, error: 'Too many requests. Please try again later.' },
  standardHeaders: true,
  legacyHeaders: false,
});

// Serve static website
app.use(express.static(PUBLIC_DIR));

// Health check
app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', service: 'Novaton Quote API' });
});

// Quote / contact endpoint
app.post('/api/quote', quoteLimiter, (req, res) => {
  try {
    const { name, phone, email, vehicle, location, message } = req.body;

    // Basic validation
    if (!name || typeof name !== 'string' || name.trim().length < 2) {
      return res.status(400).json({ success: false, error: 'Please enter your name.' });
    }
    if (!phone || typeof phone !== 'string' || phone.trim().length < 7) {
      return res.status(400).json({ success: false, error: 'Please enter a valid phone number.' });
    }
    if (!vehicle) {
      return res.status(400).json({ success: false, error: 'Please select a vehicle type.' });
    }

    const allowedVehicles = ['sedan', 'suv', '3row'];
    if (!allowedVehicles.includes(vehicle)) {
      return res.status(400).json({ success: false, error: 'Invalid vehicle type.' });
    }

    // Sanitize & build lead object
    const lead = {
      id: Date.now().toString(36) + Math.random().toString(36).slice(2, 7),
      name: name.trim().slice(0, 100),
      phone: phone.trim().slice(0, 30),
      email: (email || '').trim().slice(0, 120),
      vehicle,
      location: (location || '').trim().slice(0, 150),
      message: (message || '').trim().slice(0, 1000),
      createdAt: new Date().toISOString(),
      status: 'new',
    };

    // Append to leads.json
    const raw = fs.readFileSync(LEADS_FILE, 'utf8');
    const leads = JSON.parse(raw || '[]');
    leads.push(lead);
    fs.writeFileSync(LEADS_FILE, JSON.stringify(leads, null, 2), 'utf8');

    console.log(`[NEW LEAD] ${lead.name} · ${lead.phone} · ${lead.vehicle} · ${lead.id}`);

    // Success response
    res.json({
      success: true,
      message: 'Thanks! We’ll reach out shortly to confirm your quote and schedule.',
      id: lead.id,
    });
  } catch (err) {
    console.error('Quote error:', err);
    res.status(500).json({ success: false, error: 'Something went wrong. Please try again or text us directly.' });
  }
});

// Simple admin view of leads (protect later with a password or remove in production)
app.get('/api/leads', (req, res) => {
  // Very basic protection: require ?key=novaton2026 (change this!)
  if (req.query.key !== process.env.ADMIN_KEY && req.query.key !== 'novaton2026') {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  try {
    const leads = JSON.parse(fs.readFileSync(LEADS_FILE, 'utf8') || '[]');
    res.json({ count: leads.length, leads: leads.reverse() });
  } catch (err) {
    res.status(500).json({ error: 'Could not read leads' });
  }
});

// Fallback: serve index.html for any non-API route (SPA-style)
app.get('*', (req, res) => {
  res.sendFile(path.join(PUBLIC_DIR, 'index.html'));
});

app.listen(PORT, () => {
  console.log(`\n  Novaton backend running at http://localhost:${PORT}`);
  console.log(`  Website:     http://localhost:${PORT}`);
  console.log(`  Health:      http://localhost:${PORT}/api/health`);
  console.log(`  Leads admin: http://localhost:${PORT}/api/leads?key=novaton2026\n`);
});
