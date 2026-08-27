with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\gov-portals.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the entire script section
old_script = '''  <script>
    function filterPortals(cat) {
      document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
      event.target.classList.add('active');

      const cards = document.querySelectorAll('.portal-card');
      cards.forEach(card => {
        if (cat === 'all' || card.getAttribute('data-cat') === cat) {
          card.classList.remove('hidden');
        } else {
          card.classList.add('hidden');
        }
      });
    }

    function copyGovAutofill() {
      const storedCase = localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_temp_case');
      let c = { caseId: "JP-829104", disputeTitle: "Tenancy Deposit Recovery", amount: "₹20,000", claimant: "Tenant", respondent: "Landlord" };
      if (storedCase) {
        try { c = JSON.parse(storedCase); } catch(e) {}
      }

      const isSigned = localStorage.getItem('juris_advocate_signed') === 'true';
      const bondSerial = localStorage.getItem('juris_bond_serial') || 'BOND-DEL-2026-8921';
      const advName = localStorage.getItem('juris_advocate_name') || 'Adv. Rajeshwari Sen';
      const advBar = localStorage.getItem('juris_advocate_bar') || 'D/2941/2014';

      let advocateCitation = isSigned 
        ? `\nADVOCATE ENDORSEMENT & BOND: Certified under ${bondSerial} by ${advName} (Bar Reg: ${advBar}). Legal merit vetted under Advocates Act, 1961.`
        : `\nADVOCATE BOND STATUS: Pending Advocate Digital Signature (Required for Commission listing).`;

      const formatted = `COMPLAINANT: ${c.claimant || 'Tenant'}\nOPPOSITE PARTY: ${c.respondent || 'Landlord'}\nDISPUTE: ${c.disputeTitle || 'Security Deposit Recovery'}\nTOTAL CLAIM AMOUNT: ${c.amount || '₹20,000'}\nGROUNDS: Unlawful retention of security deposit despite clean flat handover under Section 73 Indian Contract Act.\nDEMAND NOTICE SERVED: 15-Day Statutory Notice Dispatched.${advocateCitation}`;
      
      navigator.clipboard.writeText(formatted).then(() => {
        alert('Case data & Advocate Bond citation formatted and copied! You can paste it directly into the portal complaint form description box.');
      });
    }

    document.addEventListener('DOMContentLoaded', () => {
      const storedCase = localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_temp_case');
      if (storedCase) {
        try {
          const c = JSON.parse(storedCase);
          if (c.caseId) document.getElementById('matchedCaseRef').textContent = `Case ${c.caseId} (${c.disputeTitle || 'Tenancy & Security Deposit'})`;
        } catch(e) {}
      }

      // Check Advocate Bond Status
      if (localStorage.getItem('juris_advocate_signed') === 'true') {
        const bondSerial = localStorage.getItem('juris_bond_serial') || 'BOND-DEL-2026-8921';
        const advName = localStorage.getItem('juris_advocate_name') || 'Adv. Rajeshwari Sen';
        
        const gateBox = document.getElementById('advocateBondGateBox');
        gateBox.className = 'p-4 sm:p-5 rounded-2xl border-2 border-emerald-400 bg-emerald-50 text-emerald-950 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-sm';
        
        document.getElementById('bondGateIcon').textContent = 'verified';
        document.getElementById('bondGateTitle').textContent = `Advocate Bond Order Active: ${bondSerial}`;
        document.getElementById('bondGatePill').className = 'text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-200 text-emerald-900 uppercase';
        document.getElementById('bondGatePill').textContent = 'Bond Affixed ✓';
        document.getElementById('bondGateDesc').textContent = `Case endorsed by ${advName}. Statutory 15-day notice and portal submission are authorized.`;
        document.getElementById('bondGateBtn').textContent = 'View Bond Order';
      }
    });
  </script>'''

new_script = '''  <script>
    function filterPortals(cat) {
      document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
      event.target.classList.add('active');

      const cards = document.querySelectorAll('.portal-card');
      cards.forEach(card => {
        if (cat === 'all' || card.getAttribute('data-cat') === cat) {
          card.classList.remove('hidden');
        } else {
          card.classList.add('hidden');
        }
      });
    }

    function copyGovAutofill() {
      const storedCase = localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_temp_case');
      let c = { caseId: "JP-829104", disputeTitle: "Tenancy Deposit Recovery", amount: "₹20,000", claimant: "Tenant", respondent: "Landlord" };
      if (storedCase) {
        try { c = JSON.parse(storedCase); } catch(e) {}
      }

      const isSigned = localStorage.getItem('juris_advocate_signed') === 'true';
      const bondSerial = localStorage.getItem('juris_bond_serial') || 'BOND-DEL-2026-8921';
      const advName = localStorage.getItem('juris_advocate_name') || 'Adv. Rajeshwari Sen';
      const advBar = localStorage.getItem('juris_advocate_bar') || 'D/2941/2014';

      let advocateCitation = isSigned 
        ? `\nADVOCATE ENDORSEMENT & BOND: Certified under ${bondSerial} by ${advName} (Bar Reg: ${advBar}). Legal merit vetted under Advocates Act, 1961.`
        : `\nADVOCATE BOND STATUS: Pending Advocate Digital Signature (Required for Commission listing).`;

      const formatted = `COMPLAINANT: ${c.claimant || 'Tenant'}\nOPPOSITE PARTY: ${c.respondent || 'Landlord'}\nDISPUTE: ${c.disputeTitle || 'Security Deposit Recovery'}\nTOTAL CLAIM AMOUNT: ${c.amount || '₹20,000'}\nGROUNDS: Unlawful retention of security deposit despite clean flat handover under Section 73 Indian Contract Act.\nDEMAND NOTICE SERVED: 15-Day Statutory Notice Dispatched.${advocateCitation}`;
      
      navigator.clipboard.writeText(formatted).then(() => {
        alert('Case data & Advocate Bond citation formatted and copied! You can paste it directly into the portal complaint form description box.');
      });
    }

    // Populate matched recommendation from real justiceRoute data
    function populateMatchedRecommendation(justiceRoute) {
      if (!justiceRoute || !justiceRoute.recommendedRoute) return;

      const rec = justiceRoute.recommendedRoute;
      const caseRef = document.getElementById('matchedCaseRef');
      const portalName = document.querySelector('#matchedGovBox h2');
      const portalDesc = document.querySelector('#matchedGovBox .space-y-1.5 p');
      const portalLink = document.querySelector('#matchedGovBox a[target="_blank"]');

      // Update case reference
      const proceedData = JSON.parse(sessionStorage.getItem('juris_case_proceed') || localStorage.getItem('juris_case_proceed') || '{}');
      if (proceedData.confirmedCase?.caseId) {
        caseRef.textContent = `Case ${proceedData.confirmedCase.caseId} (${proceedData.confirmedCase.disputeTitle || 'Legal Dispute'})`;
      }

      // Update matched portal info
      if (rec.portalName) {
        portalName.textContent = rec.portalName;
      }
      if (rec.description) {
        portalDesc.textContent = rec.description;
      }
      if (rec.url && portalLink) {
        portalLink.href = rec.url;
        portalLink.querySelector('span').textContent = `Launch ${rec.portalName || 'Portal'}`;
      }

      // If there are alternative routes, we could highlight those portal cards
      if (justiceRoute.alternativeRoutes && justiceRoute.alternativeRoutes.length > 0) {
        justiceRoute.alternativeRoutes.forEach(alt => {
          const card = document.querySelector(`.portal-card[data-portal="${alt.portalId}"]`);
          if (card) {
            card.classList.add('ring-2', 'ring-tertiary-brass');
            const badge = document.createElement('span');
            badge.className = 'absolute -top-2 -right-2 px-2 py-0.5 bg-tertiary-container text-on-tertiary-container text-[10px] font-bold rounded-full';
            badge.textContent = 'Alternative Route';
            card.style.position = 'relative';
            card.appendChild(badge);
          }
        });
      }
    }

    document.addEventListener('DOMContentLoaded', () => {
      // 1. Retrieve stored /api/case/proceed response
      const proceedData = JSON.parse(sessionStorage.getItem('juris_case_proceed') || localStorage.getItem('juris_case_proceed') || '{}');
      
      if (!proceedData.justiceRoute) {
        // No justiceRoute data, keep hardcoded fallback
        // Still update case ref from confirmed case if available
        const confirmedCase = proceedData.confirmedCase || JSON.parse(localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || '{}');
        if (confirmedCase.caseId) {
          document.getElementById('matchedCaseRef').textContent = `Case ${confirmedCase.caseId} (${confirmedCase.disputeTitle || 'Legal Dispute'})`;
        }
      } else {
        // Populate with real justiceRoute data
        populateMatchedRecommendation(proceedData.justiceRoute);
      }

      // Check Advocate Bond Status
      if (localStorage.getItem('juris_advocate_signed') === 'true') {
        const bondSerial = localStorage.getItem('juris_bond_serial') || 'BOND-DEL-2026-8921';
        const advName = localStorage.getItem('juris_advocate_name') || 'Adv. Rajeshwari Sen';
        
        const gateBox = document.getElementById('advocateBondGateBox');
        gateBox.className = 'p-4 sm:p-5 rounded-2xl border-2 border-emerald-400 bg-emerald-50 text-emerald-950 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-sm';
        
        document.getElementById('bondGateIcon').textContent = 'verified';
        document.getElementById('bondGateTitle').textContent = `Advocate Bond Order Active: ${bondSerial}`;
        document.getElementById('bondGatePill').className = 'text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-200 text-emerald-900 uppercase';
        document.getElementById('bondGatePill').textContent = 'Bond Affixed ✓';
        document.getElementById('bondGateDesc').textContent = `Case endorsed by ${advName}. Statutory 15-day notice and portal submission are authorized.`;
        document.getElementById('bondGateBtn').textContent = 'View Bond Order';
      }
    });
  </script>'''

content = content.replace(old_script, new_script)

with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\gov-portals.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('SUCCESS: Updated gov-portals.html')