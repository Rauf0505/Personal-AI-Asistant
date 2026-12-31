const express = require('express');
const { makeWASocket, useMultiFileAuthState, DisconnectReason, fetchLatestBaileysVersion } = require('@whiskeysockets/baileys');
const pino = require('pino');
const QRCode = require('qrcode');
const fs = require('fs');
const path = require('path');
const os = require('os');

const sessionPath = process.env.WHATSAPP_SESSION_PATH || path.join(os.tmpdir(), 'whatsapp_baileys_session');
const port = process.env.PORT || 3001;
const bridgeToken = process.env.WHATSAPP_BRIDGE_TOKEN;

if (!bridgeToken) throw new Error('WHATSAPP_BRIDGE_TOKEN is required');

const app = express();
app.use(express.json());
app.use((req, res, next) => {
    if (req.get('Authorization') !== `Bearer ${bridgeToken}`) return res.sendStatus(401);
    next();
});

let sock = null;
let qrCodeData = null;
let isLoggedIn = false;
let phoneNumber = null;
let stopping = false;
let connectionError = null;

// Ensure session directory exists
if (!fs.existsSync(sessionPath)) {
    fs.mkdirSync(sessionPath, { recursive: true });
}

async function initializeWhatsApp() {
    try {
        const { state, saveCreds } = await useMultiFileAuthState(sessionPath);
        const { version } = await fetchLatestBaileysVersion();

        sock = makeWASocket({
            version,
            auth: state,
            logger: pino({ level: 'silent' }),
            browser: ['Kanso AI', 'Chrome', '1.0.0'],
            syncFullHistory: false,
            markOnlineOnConnect: true
        });
        connectionError = null;

        console.log('[WhatsApp Client] Baileys socket created');

        sock.ev.on('creds.update', saveCreds);

        sock.ev.on('connection.update', async (update) => {
            const { connection, lastDisconnect, qr } = update;

            if (qr) {
                try {
                    connectionError = null;
                    qrCodeData = await QRCode.toDataURL(qr);
                    console.log('[WhatsApp Client] QR code generated');
                } catch (err) {
                    console.error('[WhatsApp Client] QR generation error:', err);
                }
            }

            if (connection === 'close') {
                const statusCode = lastDisconnect?.error?.output?.statusCode;
                const shouldReconnect = statusCode !== DisconnectReason.loggedOut;
                
                isLoggedIn = false;
                qrCodeData = null;
                phoneNumber = null;
                
                if (shouldReconnect && !stopping) {
                    console.log('[WhatsApp Client] Connection closed, reconnecting...', statusCode);
                    setTimeout(initializeWhatsApp, 5000);
                } else {
                    if (!stopping) connectionError = 'This linked device was logged out. Reset pairing and scan a new QR code.';
                }
            } else if (connection === 'open') {
                isLoggedIn = true;
                connectionError = null;
                qrCodeData = null;
                phoneNumber = sock.user?.id?.split(':')[0] || 'unknown';
                console.log('[WhatsApp Client] Connected! Phone:', phoneNumber);
            }
        });

        console.log('[WhatsApp Client] Baileys initialized');
    } catch (err) {
        console.error('[WhatsApp Client] Initialization error:', err);
        connectionError = 'Could not initialize WhatsApp. Check the server connection and retry.';
        setTimeout(initializeWhatsApp, 10000);
    }
}

// API Endpoints
app.get('/api/qr', (req, res) => {
    if (qrCodeData) {
        res.json({ qr: qrCodeData, status: 'qr_ready' });
    } else if (isLoggedIn) {
        res.json({ status: 'connected', phone_number: phoneNumber });
    } else {
        res.json({ status: 'waiting' });
    }
});

app.get('/api/status', (req, res) => {
    if (isLoggedIn) {
        res.json({ status: 'connected', phone_number: phoneNumber });
    } else if (connectionError) {
        res.json({ status: 'error', error: connectionError });
    } else if (qrCodeData) {
        res.json({ status: 'qr_ready', qr: qrCodeData });
    } else {
        res.json({ status: 'waiting' });
    }
});

app.post('/api/disconnect', async (req, res) => {
    stopping = true;
    try {
        const unlinked = Boolean(sock && isLoggedIn);
        if (unlinked) await sock.logout();
        sock = null;
        isLoggedIn = false;
        qrCodeData = null;
        phoneNumber = null;
        res.json({ status: 'disconnected', unlinked });
    } catch (err) {
        stopping = false;
        res.status(502).json({ error: 'Could not log out of WhatsApp.' });
    }
});

// Start server
app.listen(port, '127.0.0.1', () => {
    console.log(`[WhatsApp Client] Server running on port ${port}`);
    initializeWhatsApp().catch(err => {
        console.error('[WhatsApp Client] Fatal error:', err);
    });
});

process.on('SIGINT', async () => {
    console.log('[WhatsApp Client] Shutting down...');
    process.exit(0);
});

process.on('SIGTERM', async () => {
    console.log('[WhatsApp Client] Shutting down...');
    process.exit(0);
});
