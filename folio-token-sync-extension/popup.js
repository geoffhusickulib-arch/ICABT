function parseJwt(token) {
  try {
    const parts = token.split('.');
    if (parts.length < 2) return null;
    let base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    while (base64.length % 4) {
      base64 += '=';
    }
    const jsonPayload = decodeURIComponent(atob(base64).split('').map(function(c) {
      return '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2);
    }).join(''));
    return JSON.parse(jsonPayload);
  } catch (e) {
    return null;
  }
}

function formatRemainingTime(expSeconds) {
  if (!expSeconds) return '';
  const now = Math.floor(Date.now() / 1000);
  const diff = expSeconds - now;
  if (diff <= 0) return 'Expired';
  const mins = Math.floor(diff / 60);
  const secs = diff % 60;
  return `${mins}m ${secs}s remaining`;
}

function findFolioToken(callback) {
  // Query all cookies on ebsco.com and folio.ebsco.com
  chrome.cookies.getAll({}, function(cookies) {
    if (!cookies || cookies.length === 0) {
      return callback(null);
    }

    function isAccessTok(tok) {
      if (!tok || typeof tok !== 'string' || !tok.startsWith('eyJ')) return false;
      const p = parseJwt(tok);
      return !p || p.typ !== 'Refresh';
    }

    // 1. Look for cookie named folioAccessToken with an Access token
    let matched = cookies.find(c => c.name === 'folioAccessToken' && isAccessTok(c.value));

    // 2. Look for any cookie with name containing 'access' on ebsco domain
    if (!matched) {
      matched = cookies.find(c => (c.domain && c.domain.includes('ebsco')) && /access/i.test(c.name) && isAccessTok(c.value));
    }

    // 3. Look for any cookie with name containing 'token' (excluding refresh) on an ebsco domain
    if (!matched) {
      matched = cookies.find(c => (c.domain && c.domain.includes('ebsco')) && /token/i.test(c.name) && !/refresh/i.test(c.name) && isAccessTok(c.value));
    }

    // 4. Look for any cookie whose value is an access JWT
    if (!matched) {
      matched = cookies.find(c => isAccessTok(c.value));
    }

    if (matched) {
      return callback(matched.value);
    }
    callback(null);
  });
}

function sync() {
  const badge = document.getElementById('statusBadge');
  const details = document.getElementById('statusDetails');
  const expiry = document.getElementById('expiryDetails');

  badge.className = 'status-badge badge-loading';
  badge.textContent = '⏳ Looking for token...';
  details.textContent = 'Inspecting FOLIO browser session...';
  expiry.style.display = 'none';

  findFolioToken(function(token) {
    if (!token) {
      badge.className = 'status-badge badge-error';
      badge.textContent = '⚠️ No FOLIO Token Found';
      details.innerHTML = 'Please make sure you are logged into FOLIO in Chrome, then click Re-Sync.';
      return;
    }

    // Decode token info
    const payload = parseJwt(token);
    let expiryText = '';
    if (payload && payload.exp) {
      const expDate = new Date(payload.exp * 1000);
      const remaining = formatRemainingTime(payload.exp);
      expiryText = `⏱️ Expires at ${expDate.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})} (${remaining})`;
    }

    // Copy to clipboard
    try {
      navigator.clipboard.writeText(token);
    } catch (e) {
      console.warn('Clipboard write failed:', e);
    }

    // Send to ICAT server
    fetch('http://localhost:8765/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ auth_token: token })
    })
    .then(r => r.json())
    .then(() => {
      badge.className = 'status-badge badge-success';
      badge.textContent = '✅ Synced to ICAT!';
      details.innerHTML = 'Token pushed directly into ICAT & copied to clipboard.';
      if (expiryText) {
        expiry.style.display = 'block';
        expiry.textContent = expiryText;
      }
    })
    .catch(() => {
      // Server not reachable (maybe not started yet)
      badge.className = 'status-badge badge-warning';
      badge.textContent = '📋 Copied to Clipboard!';
      details.innerHTML = 'Token copied to clipboard! (Launch ICAT at localhost:8765 to auto-connect).';
      if (expiryText) {
        expiry.style.display = 'block';
        expiry.textContent = expiryText;
      }
    });
  });
}

document.addEventListener('DOMContentLoaded', function() {
  sync();
  document.getElementById('syncBtn').addEventListener('click', sync);
});
