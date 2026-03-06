#!/bin/bash
# Test connexion admin@eni.local. Usage: ./test-login-admin.sh [mot_de_passe]
PASS="${1:-Admin123!}"
python3 -c "
import json, sys
p = sys.argv[1] if len(sys.argv) > 1 else 'Admin123!'
with open('/tmp/login.json','w') as f:
    json.dump({'email':'admin@eni.local','password': p}, f)
" "$PASS"
curl -s -X POST http://127.0.0.1:5000/auth/login -H 'Content-Type: application/json' -d @/tmp/login.json
echo ""
