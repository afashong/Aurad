# ─── TLS/SSL Configuration for AURA ───────────────────────────────────────────
# This directory should contain:
#   - fullchain.pem    (certificate + intermediate CA)
#   - privkey.pem      (private key)
#   - dhparam.pem      (Diffie-Hellman parameters) - optional but recommended
#
# For Let's Encrypt (auto-renewal recommended):
#   1. Install certbot: apt install certbot python3-certbot-nginx
#   2. Run: certbot --nginx -d aura.ecobank.com
#
# For internal CA:
#   1. Request cert from Ecobank PKI team
#   2. Convert to PEM format if needed
#   3. Place fullchain.pem and privkey.pem here
#
# Generate self-signed for testing:
#   openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
#     -keyout privkey.pem -out fullchain.pem \
#     -subj "/C=GH/L=Accra/O=Ecobank/CN=aura.internal"
#
# Generate DH params (optional, enhances forward secrecy):
#   openssl dhparam -out dhparam.pem 2048
# ───────────────────────────────────────────────────────────────────────────────

# Placeholder - replace with real certificates for production