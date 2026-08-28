(function () {
  'use strict';

  const SOS_API_ENDPOINT = '/api/v1/sos/trigger';
  const COUNTDOWN_DURATION = 5000;
  const SILENT_TRIGGER_HOLD_DURATION = 3000;
  const ESC_KEY = 'Escape';

  let countdownTimer = null;
  let escapeHoldTimer = null;
  let isEscapePressed = false;
  let isCountdownActive = false;
  let isSilentTriggerActive = false;

  function createSOSButton() {
    const button = document.createElement('button');
    button.id = 'nyaya-sos-button';
    button.setAttribute('aria-label', 'Emergency SOS');
    button.setAttribute('title', 'Click for emergency assistance (hold ESC for 3s for silent trigger)');
    button.innerHTML = `
      <span class="sos-text">SOS</span>
      <span class="sos-pulse" aria-hidden="true"></span>
    `;
    return button;
  }

  function createCountdownOverlay() {
    const overlay = document.createElement('div');
    overlay.id = 'nyaya-sos-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', 'Emergency countdown');
    overlay.innerHTML = `
      <div class="sos-overlay-content">
        <div class="sos-countdown-number" aria-live="polite" aria-atomic="true">5</div>
        <p class="sos-countdown-text">Sending emergency alert...</p>
        <button id="nyaya-sos-cancel" class="sos-cancel-btn" type="button">Cancel</button>
      </div>
    `;
    return overlay;
  }

  function createConfirmationOverlay(message, isError = false) {
    const overlay = document.createElement('div');
    overlay.id = 'nyaya-sos-confirmation';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', isError ? 'Emergency alert failed' : 'Emergency alert sent');
    overlay.innerHTML = `
      <div class="sos-confirmation-content ${isError ? 'error' : ''}">
        <div class="sos-confirmation-icon" aria-hidden="true">
          ${isError
            ? '<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line></svg>'
            : '<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>'
          }
        </div>
        <p class="sos-confirmation-message">${escapeHtml(message)}</p>
        <button id="nyaya-sos-dismiss" class="sos-dismiss-btn" type="button">Dismiss</button>
      </div>
    `;
    return overlay;
  }

  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  function getUserId() {
    return (typeof window.NYAYA_USER_ID !== 'undefined' && window.NYAYA_USER_ID)
      ? window.NYAYA_USER_ID
      : 'anonymous-user';
  }

  function getGeolocation() {
    return new Promise((resolve) => {
      if (!navigator.geolocation) {
        resolve({ latitude: null, longitude: null, error: 'Geolocation not supported' });
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (position) => {
          resolve({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            error: null
          });
        },
        (error) => {
          let errorMsg = 'Location permission denied';
          if (error.code === error.TIMEOUT) errorMsg = 'Location request timed out';
          else if (error.code === error.POSITION_UNAVAILABLE) errorMsg = 'Location unavailable';
          resolve({ latitude: null, longitude: null, error: errorMsg });
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
      );
    });
  }

  async function triggerSOS(isSilent = false) {
    const userId = getUserId();
    const geo = await getGeolocation();

    const payload = {
      userId,
      latitude: geo.latitude,
      longitude: geo.longitude
    };

    try {
      const response = await fetch(SOS_API_ENDPOINT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await response.json();

      if (!isSilent) {
        let message = '';
        if (data.deliveryStatus && Array.isArray(data.deliveryStatus)) {
          const failed = data.deliveryStatus.filter(s => s.status === 'failed');
          if (failed.length === 0) {
            message = `Alert sent to ${data.deliveryStatus.length} of ${data.deliveryStatus.length} contacts`;
          } else if (failed.length === data.deliveryStatus.length) {
            message = 'Alert failed to send to all contacts';
          } else {
            message = `Alert sent to ${data.deliveryStatus.length - failed.length} of ${data.deliveryStatus.length} contacts (${failed.length} failed)`;
          }
        } else if (data.message) {
          message = data.message;
        } else if (response.ok) {
          message = 'Alert sent successfully';
        } else {
          message = 'Alert failed to send';
        }

        if (geo.error) {
          message += ` — ${geo.error}`;
        }

        showConfirmation(message, !response.ok);
      }
    } catch (error) {
      if (!isSilent) {
        let message = 'Network error — alert could not be sent';
        if (geo.error) {
          message += ` — ${geo.error}`;
        }
        showConfirmation(message, true);
      }
    }
  }

  function showCountdownOverlay() {
    if (isCountdownActive) return;
    isCountdownActive = true;

    const overlay = createCountdownOverlay();
    document.body.appendChild(overlay);

    const countdownEl = overlay.querySelector('.sos-countdown-number');
    const cancelBtn = overlay.querySelector('#nyaya-sos-cancel');

    let remaining = COUNTDOWN_DURATION / 1000;
    countdownEl.textContent = remaining;

    cancelBtn.addEventListener('click', cancelCountdown);

    function updateCountdown() {
      remaining -= 1;
      if (remaining > 0) {
        countdownEl.textContent = remaining;
      } else {
        clearInterval(countdownTimer);
        hideCountdownOverlay();
        triggerSOS(false);
      }
    }

    countdownTimer = setInterval(updateCountdown, 1000);

    function cancelCountdown() {
      clearInterval(countdownTimer);
      hideCountdownOverlay();
    }

    function hideCountdownOverlay() {
      isCountdownActive = false;
      cancelBtn.removeEventListener('click', cancelCountdown);
      overlay.remove();
    }
  }

  function showConfirmation(message, isError = false) {
    const existing = document.getElementById('nyaya-sos-confirmation');
    if (existing) existing.remove();

    const overlay = createConfirmationOverlay(message, isError);
    document.body.appendChild(overlay);

    const dismissBtn = overlay.querySelector('#nyaya-sos-dismiss');
    dismissBtn.addEventListener('click', () => overlay.remove());

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) overlay.remove();
    });
  }

  function initSOSButton() {
    const button = createSOSButton();
    document.body.appendChild(button);

    button.addEventListener('click', () => {
      if (!isCountdownActive && !isSilentTriggerActive) {
        showCountdownOverlay();
      }
    });
  }

  function handleEscapeKeyDown(e) {
    if (e.key !== ESC_KEY || isEscapePressed || isCountdownActive || isSilentTriggerActive) return;
    isEscapePressed = true;

    escapeHoldTimer = setTimeout(() => {
      isSilentTriggerActive = true;
      triggerSOS(true);
      isSilentTriggerActive = false;
    }, SILENT_TRIGGER_HOLD_DURATION);
  }

  function handleEscapeKeyUp(e) {
    if (e.key !== ESC_KEY) return;
    isEscapePressed = false;
    if (escapeHoldTimer) {
      clearTimeout(escapeHoldTimer);
      escapeHoldTimer = null;
    }
  }

  function handleBlur() {
    if (isEscapePressed && escapeHoldTimer) {
      clearTimeout(escapeHoldTimer);
      escapeHoldTimer = null;
    }
    isEscapePressed = false;
  }

  function init() {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', init);
      return;
    }

    initSOSButton();
    document.addEventListener('keydown', handleEscapeKeyDown);
    document.addEventListener('keyup', handleEscapeKeyUp);
    window.addEventListener('blur', handleBlur);
  }

  init();
})();