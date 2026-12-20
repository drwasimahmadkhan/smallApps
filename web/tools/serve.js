#!/usr/bin/env node
// Tiny static server for local testing: serves the repo root on :8080.
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon' };
const port = Number(process.env.PORT || 8080);
// SERVE_HOST, not HOST: many shells and containers set HOST to the machine's own name.
const HOST = process.env.SERVE_HOST || '127.0.0.1';
const ALLOWED_HOSTS = new Set(['127.0.0.1', 'localhost', '::1']);
if (!ALLOWED_HOSTS.has(HOST)) {
  console.error(`Refusing to bind ${HOST}: use localhost, 127.0.0.1 or ::1.`);
  process.exit(1);
}
http.createServer((req, res) => {
  let p;
  try {
    p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  } catch (e) {
    res.writeHead(400);
    return res.end('Bad request');
  }
  if (p.includes('\0')) { res.writeHead(400); return res.end('Bad request'); }
  if (p.split(/[\\/]+/).some(part => part.toLowerCase() === '.git')) { res.writeHead(403); return res.end(); }
  if (p === '/') p = '/index.html';
  if (p.endsWith('/')) p += 'index.html';
  const file = path.resolve(ROOT, '.' + p);
  if (file !== ROOT && !file.startsWith(ROOT + path.sep)) { res.writeHead(403); return res.end(); }
  fs.readFile(file, (err, buf) => {
    if (err) { res.writeHead(404); return res.end('Not found'); }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
    res.end(buf);
  });
}).listen(port, HOST, () => console.log(`smallApps on http://localhost:${port}/`));
