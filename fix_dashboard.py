with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\dashboard.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add a "Start Tracking" section after the header banner (before the notice generator)
# Find the header banner end and add the tracking section
old_header_end = '''    </div>

    <!-- Notice Generator & Action Panel -->'''

new_header_end = '''    </div>

    <!-- Start Case Tracking Section (Hidden initially, shows if no caseId yet) -->
    <div id="startTrackingSection" class="hidden bg-amber-50 border-2 border-amber-300 rounded-3xl p-6 sm:p-8 space-y-4 text-center">
      <div class="flex items-center justify-center gap-3">
        <div class="w-12 h-12 rounded-xl bg-amber-100 text-amber-800 flex items-center justify-center">
          <span class="material-symbols-outlined text-2xl">rocket_launch</span>
        </div>
        <div class="text-left">
          <h3 class="font-headline-md text-lg font-bold text-amber-950">Ready to Start Tracking Your Case</h3>
          <p class="text-xs text-amber-800 mt-1">Create a persistent case record in our system to track progress, receive deadline alerts, and manage evidence.</p>
        </div>
      </div>
      <button 
        id="startTrackingBtn"
        onclick="startCaseTracking()"
        class="w-full sm:w-auto mx-auto px-8 py-3.5 rounded-xl bg-gradient-to-r from-tertiary-container to-tertiary-fixed text-on-tertiary-container hover:from-tertiary hover:to-tertiary-container hover:text-white font-label-caps text-sm font-extrabold uppercase tracking-wider transition-all duration-300 shadow-lg transform hover:-translate-y-0.5 flex items-center justify-center gap-2">
        <span class="material-symbols-outlined">play_circle</span>
        <span>Start Tracking This Case</span>
      </button>
      <p class="text-[11px] text-amber-700">This will create your official case record and enable real-time dashboard updates.</p>
    </div>

    <!-- Case Active Indicator (Shows after tracking starts) -->
    <div id="caseActiveSection" class="hidden bg-emerald-50 border-2 border-emerald-300 rounded-3xl p-4 space-y-2">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-2 text-emerald-950">
          <span class="w-2 h-2 rounded-full bg-emerald-600 animate-pulse"></span>
          <span class="font-bold text-sm">Case Active — Live Tracking Enabled</span>
        </div>
        <span id="liveCaseId" class="text-xs font-mono bg-emerald-100 text-emerald-900 px-2 py-0.5 rounded"></span>
      </div>
      <p class="text-xs text-emerald-800">Your case is now persisted. Dashboard data will auto-refresh every 30 seconds.</p>
    </div>

    <!-- Notice Generator & Action Panel -->'''

content = content.replace(old_header_end, new_header_end)

# 2. Replace the entire script section
old_script = '''  <script>
    function copyNotice() {
      const text = document.getElementById('noticeContent').innerText;
      navigator.clipboard.writeText(text).then(() => {
        alert('Notice text & Advocate Bond citation copied to clipboard!');
      });
    }

    document.addEventListener('DOMContentLoaded', () => {
      const storedCase = localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_temp_case');
      if (storedCase) {
        try {
          const c = JSON.parse(storedCase);
          if (c.caseId) document.getElementById('dashCaseId').textContent = "CASE " + c.caseId;
          if (c.disputeTitle) document.getElementById('dashTitle').textContent = c.disputeTitle;
          if (c.amount) document.getElementById('dashAmount').textContent = c.amount;
        } catch(e) {}
      }

      if (localStorage.getItem('juris_advocate_signed') === 'true') {
        const bondSerial = localStorage.getItem('juris_bond_serial') || 'BOND-DEL-2026-8921';
        const advName = localStorage.getItem('juris_advocate_name') || 'Adv. Rajeshwari Sen';
        
        document.getElementById('dashBondBadge').className = 'text-[11px] font-mono px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold';
        document.getElementById('dashBondBadge').textContent = `Bond: ${bondSerial} ✓`;

        const advBox = document.getElementById('dashAdvocateBox');
        advBox.className = 'bg-surface rounded-3xl border-2 border-emerald-400 p-6 space-y-3 shadow-sm';
        document.getElementById('dashBondPill').className = 'text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 uppercase';
        document.getElementById('dashBondPill').textContent = 'Bond Affixed ✓';
        document.getElementById('dashBondDesc').textContent = `Endorsed by ${advName}. Notice certified for RPAD postal dispatch and portal filings.`;
      }
    });
  </script>'''

new_script = '''  <script>
    function copyNotice() {
      const text = document.getElementById('noticeContent').innerText;
      navigator.clipboard.writeText(text).then(() => {
        alert('Notice text & Advocate Bond citation copied to clipboard!');
      });
    }

    // Start case tracking - call /api/case/execute
    async function startCaseTracking() {
      const btn = document.getElementById('startTrackingBtn');
      btn.disabled = true;
      btn.innerHTML = '<span class="material-symbols-outlined animate-spin">sync</span><span>Creating Case Record...</span>';

      // Retrieve stored /api/case/proceed response
      const proceedData = JSON.parse(sessionStorage.getItem('juris_case_proceed') || localStorage.getItem('juris_case_proceed') || '{}');
      
      if (!proceedData.confirmedCase || !proceedData.rightsAnalysis || !proceedData.justiceRoute) {
        alert('Missing case data. Please complete the previous steps first.');
        btn.disabled = false;
        btn.innerHTML = '<span class="material-symbols-outlined">play_circle</span><span>Start Tracking This Case</span>';
        return;
      }

      try {
        // Call /api/case/execute
        const response = await fetch('/api/case/execute', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(proceedData)
        });

        if (!response.ok) {
          throw new Error(`API error: ${response.status}`);
        }

        const executeResult = await response.json();
        
        // Store caseId
        sessionStorage.setItem('juris_case_id', executeResult.caseId);
        localStorage.setItem('juris_case_id', executeResult.caseId);

        // Fetch initial dashboard
        await fetchDashboard(executeResult.caseId);

        // Show active section, hide start section
        document.getElementById('startTrackingSection').classList.add('hidden');
        document.getElementById('caseActiveSection').classList.remove('hidden');
        document.getElementById('liveCaseId').textContent = executeResult.caseId;

        // Update header case ID badge
        document.getElementById('dashCaseId').textContent = executeResult.caseId;

        // Start auto-refresh
        startAutoRefresh(executeResult.caseId);

      } catch (error) {
        console.error('Case execution failed:', error);
        alert('Failed to create case record. Please try again.');
        btn.disabled = false;
        btn.innerHTML = '<span class="material-symbols-outlined">play_circle</span><span>Start Tracking This Case</span>';
      }
    }

    // Fetch dashboard data from GET /api/case/{case_id}/dashboard
    async function fetchDashboard(caseId) {
      try {
        const response = await fetch(`/api/case/${caseId}/dashboard`);
        if (!response.ok) throw new Error(`API error: ${response.status}`);
        
        const dashboard = await response.json();
        populateDashboard(dashboard);
      } catch (error) {
        console.error('Dashboard fetch failed:', error);
      }
    }

    // Populate dashboard with real data
    function populateDashboard(dashboard) {
      if (!dashboard) return;

      // Update header
      if (dashboard.caseId) document.getElementById('dashCaseId').textContent = dashboard.caseId;
      if (dashboard.caseTitle) document.getElementById('dashTitle').textContent = dashboard.caseTitle;
      if (dashboard.claimAmount) document.getElementById('dashAmount').textContent = dashboard.claimAmount;
      
      // Update stage badge
      const stageBadge = document.querySelector('#dashCaseId + span');
      if (stageBadge && dashboard.currentStage) {
        stageBadge.textContent = `Stage ${dashboard.stageNumber || 1}: ${dashboard.currentStage}`;
      }

      // Update notice content if provided
      if (dashboard.noticeText) {
        document.getElementById('noticeContent').textContent = dashboard.noticeText;
      }

      // Update bond status
      if (dashboard.advocateBond) {
        const bond = dashboard.advocateBond;
        document.getElementById('dashBondBadge').className = 'text-[11px] font-mono px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold';
        document.getElementById('dashBondBadge').textContent = `Bond: ${bond.serial || 'BOND-ACTIVE'} ✓`;

        const advBox = document.getElementById('dashAdvocateBox');
        advBox.className = 'bg-surface rounded-3xl border-2 border-emerald-400 p-6 space-y-3 shadow-sm';
        document.getElementById('dashBondPill').className = 'text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 uppercase';
        document.getElementById('dashBondPill').textContent = 'Bond Affixed ✓';
        document.getElementById('dashBondDesc').textContent = `Endorsed by ${bond.advocateName || 'Advocate'}. Notice certified for RPAD postal dispatch and portal filings.`;
      }

      // Update evidence checklist
      if (dashboard.evidenceChecklist) {
        const checklistContainer = document.querySelector('.bg-surface.rounded-3xl.border-border-outline-variant\\/40 .space-y-2');
        if (checklistContainer && dashboard.evidenceChecklist.length > 0) {
          checklistContainer.innerHTML = '';
          dashboard.evidenceChecklist.forEach(item => {
            const div = document.createElement('div');
            div.className = 'flex items-center justify-between';
            div.innerHTML = `
              <span>${item.name}:</span>
              <strong class="${item.verified ? 'text-emerald-700' : 'text-amber-700'} font-bold">${item.verified ? 'Verified ✓' : 'Pending'}</strong>
            `;
            checklistContainer.appendChild(div);
          });
        }
      }

      // Update deadlines/milestones
      if (dashboard.milestones) {
        // Could add milestone timeline here
      }
    }

    // Auto-refresh dashboard every 30 seconds
    let refreshInterval = null;
    function startAutoRefresh(caseId) {
      if (refreshInterval) clearInterval(refreshInterval);
      refreshInterval = setInterval(() => {
        fetchDashboard(caseId);
      }, 30000);
    }

    document.addEventListener('DOMContentLoaded', () => {
      // Check if we already have a caseId (returning user)
      const existingCaseId = sessionStorage.getItem('juris_case_id') || localStorage.getItem('juris_case_id');
      const proceedData = JSON.parse(sessionStorage.getItem('juris_case_proceed') || localStorage.getItem('juris_case_proceed') || '{}');
      
      // Load basic case info from confirmed case
      const storedCase = localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_temp_case');
      if (storedCase) {
        try {
          const c = JSON.parse(storedCase);
          if (c.caseId) document.getElementById('dashCaseId').textContent = "CASE " + c.caseId;
          if (c.disputeTitle) document.getElementById('dashTitle').textContent = c.disputeTitle;
          if (c.amount) document.getElementById('dashAmount').textContent = c.amount;
        } catch(e) {}
      }

      // Check advocate bond status
      if (localStorage.getItem('juris_advocate_signed') === 'true') {
        const bondSerial = localStorage.getItem('juris_bond_serial') || 'BOND-DEL-2026-8921';
        const advName = localStorage.getItem('juris_advocate_name') || 'Adv. Rajeshwari Sen';
        
        document.getElementById('dashBondBadge').className = 'text-[11px] font-mono px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold';
        document.getElementById('dashBondBadge').textContent = `Bond: ${bondSerial} ✓`;

        const advBox = document.getElementById('dashAdvocateBox');
        advBox.className = 'bg-surface rounded-3xl border-2 border-emerald-400 p-6 space-y-3 shadow-sm';
        document.getElementById('dashBondPill').className = 'text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 uppercase';
        document.getElementById('dashBondPill').textContent = 'Bond Affixed ✓';
        document.getElementById('dashBondDesc').textContent = `Endorsed by ${advName}. Notice certified for RPAD postal dispatch and portal filings.`;
      }

      // If we have a caseId already, fetch dashboard and show active section
      if (existingCaseId) {
        document.getElementById('startTrackingSection').classList.add('hidden');
        document.getElementById('caseActiveSection').classList.remove('hidden');
        document.getElementById('liveCaseId').textContent = existingCaseId;
        fetchDashboard(existingCaseId);
        startAutoRefresh(existingCaseId);
      } else if (proceedData.confirmedCase) {
        // We have proceed data but no caseId yet - show start tracking button
        document.getElementById('startTrackingSection').classList.remove('hidden');
      }
    });
  </script>'''

content = content.replace(old_script, new_script)

with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\dashboard.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('SUCCESS: Updated dashboard.html')