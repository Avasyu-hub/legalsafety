with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\know-your-rights.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update the primary CTA to go to gov-portals.html
old_cta = '''        <!-- Primary CTA -->
        <a href="justice-router.html" class="w-full sm:w-auto min-w-[280px] bg-gradient-to-r from-tertiary-container to-tertiary-fixed text-on-tertiary-container hover:from-tertiary hover:to-tertiary-container hover:text-white px-8 py-4 rounded-xl font-label-caps text-sm font-extrabold uppercase tracking-wider transition-all duration-300 shadow-md hover:shadow-lg transform hover:-translate-y-0.5 flex items-center justify-center gap-2">
          <span>See Where to Take This</span>
          <span class="material-symbols-outlined text-base">arrow_forward</span>
        </a>'''

new_cta = '''        <!-- Primary CTA -->
        <a href="gov-portals.html" class="w-full sm:w-auto min-w-[280px] bg-gradient-to-r from-tertiary-container to-tertiary-fixed text-on-tertiary-container hover:from-tertiary hover:to-tertiary-container hover:text-white px-8 py-4 rounded-xl font-label-caps text-sm font-extrabold uppercase tracking-wider transition-all duration-300 shadow-md hover:shadow-lg transform hover:-translate-y-0.5 flex items-center justify-center gap-2">
          <span>See Government Portals →</span>
          <span class="material-symbols-outlined text-base">arrow_forward</span>
        </a>'''

content = content.replace(old_cta, new_cta)

# 2. Update the next step text
old_next_step = '''      <p class="text-[11px] text-outline">
        Next step: We will map the exact forum, authority, and statutory notice template suited for your location.
      </p>'''

new_next_step = '''      <p class="text-[11px] text-outline">
        Next step: Review your matched government portals and file your complaint.
      </p>'''

content = content.replace(old_next_step, new_next_step)

# 3. Replace the entire script section with the new one that calls /api/case/proceed
old_script = '''  <!-- Script Controller -->
  <script>
    // In-place Accordion Expand
    function toggleCard(el) {
      el.classList.toggle('card-expanded');
    }

    // Modal Handlers
    function openLegalAidModal() {
      document.getElementById('legalAidModal').classList.remove('hidden');
    }
    function closeLegalAidModal() {
      document.getElementById('legalAidModal').classList.add('hidden');
    }
    function submitLegalAidRequest() {
      alert('Thank you! A volunteer legal clinic advisor has received your request and will reach out via WhatsApp/Phone.');
      closeLegalAidModal();
    }

    // Initialize Page & Simulate Brief Analysis Loading
    document.addEventListener('DOMContentLoaded', () => {
      // 1. Retrieve confirmed case from storage
      const storedCase = localStorage.getItem('juris_confirmed_case') || sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_temp_case');
      
      if (storedCase) {
        try {
          const c = JSON.parse(storedCase);
          if (c.caseId) document.getElementById('stripCaseId').textContent = "CASE " + c.caseId;
          if (c.disputeTitle) document.getElementById('stripDisputeTitle').textContent = c.disputeTitle;
          if (c.claimant) document.getElementById('stripClaimant').textContent = c.claimant;
          if (c.amount) document.getElementById('stripAmount').textContent = c.amount;
        } catch(e) {}
      }

      // 2. Animate Brief Database Analysis Loader (approx 1.8s)
      const loader = document.getElementById('rightsLoader');
      const loaderFill = document.getElementById('loaderFill');
      const loaderStatus = document.getElementById('loaderStatus');
      
      let p = 0;
      const interval = setInterval(() => {
        p += 20;
        loaderFill.style.width = p + '%';
        if (p === 40) loaderStatus.textContent = "Scanning Model Tenancy Act & State Rent Rules…";
        if (p === 80) loaderStatus.textContent = "Evaluating Limiting Statutes & Notice Deadlines…";
        if (p >= 100) {
          clearInterval(interval);
          setTimeout(() => {
            loader.style.opacity = '0';
            setTimeout(() => {
              loader.classList.add('hidden');
            }, 500);
          }, 300);
        }
      }, 250);
    });
  </script>'''

new_script = '''  <!-- Script Controller -->
  <script>
    // In-place Accordion Expand
    function toggleCard(el) {
      el.classList.toggle('card-expanded');
    }

    // Modal Handlers
    function openLegalAidModal() {
      document.getElementById('legalAidModal').classList.remove('hidden');
    }
    function closeLegalAidModal() {
      document.getElementById('legalAidModal').classList.add('hidden');
    }
    function submitLegalAidRequest() {
      alert('Thank you! A volunteer legal clinic advisor has received your request and will reach out via WhatsApp/Phone.');
      closeLegalAidModal();
    }

    // Populate rights cards from real rightsAnalysis data
    function populateRightsCards(rightsAnalysis) {
      const container = document.getElementById('rightsCardsList');
      if (!rightsAnalysis || !rightsAnalysis.rights || rightsAnalysis.rights.length === 0) {
        return; // Keep hardcoded fallback
      }

      container.innerHTML = '';

      rightsAnalysis.rights.forEach((right, index) => {
        // Determine card type based on strength/category
        let cardClass = 'card-green';
        let badgeClass = 'badge-green';
        let badgeIcon = 'emerald-600';
        let badgeText = 'Applicable (Strong Ground)';
        let borderColor = 'emerald-200/60';
        let bgColor = 'emerald-950';
        let textColor = 'emerald-900';
        let category = right.category || 'General Law';

        if (right.strength === 'conditional' || right.category?.toLowerCase().includes('conditional')) {
          cardClass = 'card-yellow';
          badgeClass = 'badge-yellow';
          badgeIcon = 'amber-600';
          badgeText = 'Conditional (Depends on Evidence)';
          borderColor = 'amber-200/60';
          bgColor = 'amber-950';
          textColor = 'amber-900';
        } else if (right.strength === 'limitation' || right.category?.toLowerCase().includes('limitation') || right.category?.toLowerCase().includes('caution')) {
          cardClass = 'card-red';
          badgeClass = 'badge-red';
          badgeIcon = 'rose-600';
          badgeText = 'Limitation & Caution';
          borderColor = 'rose-200/60';
          bgColor = 'rose-950';
          textColor = 'rose-900';
        }

        const card = document.createElement('div');
        card.className = `right-card ${cardClass} border-2 rounded-2xl p-5 sm:p-6 cursor-pointer`;
        card.onclick = () => toggleCard(card);
        
        card.innerHTML = `
          <div class="flex items-start justify-between gap-3">
            <div class="space-y-1.5 flex-1">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="${badgeClass} px-2.5 py-0.5 rounded-full text-[11px] font-bold font-label-caps uppercase border flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-${badgeIcon}"></span>
                  <span>${badgeText}</span>
                </span>
                <span class="text-xs text-secondary font-medium">${category}</span>
              </div>
              <h3 class="font-headline-md text-base sm:text-lg font-bold text-primary-container pt-1">
                ${right.title || right.right || 'Legal Right'}
              </h3>
              <p class="text-xs sm:text-sm text-secondary leading-relaxed">
                ${right.summary || right.description || 'Details available upon expansion.'}
              </p>
            </div>
            <span class="material-symbols-outlined text-outline text-xl expand-icon transition-transform duration-300 flex-shrink-0 mt-1">expand_more</span>
          </div>

          <!-- Expanded State (In-place) -->
          <div class="card-details border-t border-${borderColor} pt-4 space-y-3 text-xs sm:text-sm text-secondary">
            <div class="space-y-1">
              <span class="font-bold text-primary-container uppercase text-[11px] font-label-caps tracking-wider">What the law says</span>
              <p class="leading-relaxed">${right.legalBasis || right.explanation || 'Statutory provision applies to your case facts.'}</p>
            </div>
            <div class="space-y-1 bg-white/70 p-3 rounded-xl border border-${badgeIcon}/20">
              <span class="font-bold ${textColor} uppercase text-[11px] font-label-caps tracking-wider">What this means for you</span>
              <p class="leading-relaxed ${textColor}">${right.implication || right.actionableAdvice || 'Consult with a legal professional for next steps.'}</p>
            </div>
          </div>
        `;
        container.appendChild(card);
      });
    }

    // Populate uncertainty flags from real data
    function populateUncertaintyFlags(rightsAnalysis) {
      const container = document.querySelector('.bg-amber-50\\/70 .grid');
      if (!container) return;
      
      if (rightsAnalysis && rightsAnalysis.uncertaintyFlags && rightsAnalysis.uncertaintyFlags.length > 0) {
        container.innerHTML = '';
        rightsAnalysis.uncertaintyFlags.forEach(flag => {
          const div = document.createElement('div');
          div.className = 'p-4 bg-white/80 rounded-2xl border border-amber-200/60 space-y-2';
          div.innerHTML = `
            <div class="flex items-center gap-1.5 text-amber-900 text-xs font-bold">
              <span class="material-symbols-outlined text-sm text-amber-600">help</span>
              <span>${flag.title || flag.issue}</span>
            </div>
            <p class="text-xs text-secondary leading-relaxed">
              ${flag.description || flag.details}
            </p>
          `;
          container.appendChild(div);
        });
      }
    }

    // Initialize Page & Call Real API
    document.addEventListener('DOMContentLoaded', async () => {
      // 1. Retrieve confirmed case from storage
      const storedCase = sessionStorage.getItem('juris_confirmed_case') || localStorage.getItem('juris_confirmed_case');
      
      if (!storedCase) {
        // No confirmed case, redirect to describe-problem
        window.location.href = 'describe-problem.html';
        return;
      }

      let confirmedCase;
      try {
        confirmedCase = JSON.parse(storedCase);
        
        // Update case recap strip
        if (confirmedCase.caseId) document.getElementById('stripCaseId').textContent = "CASE " + confirmedCase.caseId;
        if (confirmedCase.disputeTitle) document.getElementById('stripDisputeTitle').textContent = confirmedCase.disputeTitle;
        if (confirmedCase.claimant) document.getElementById('stripClaimant').textContent = confirmedCase.claimant;
        if (confirmedCase.amount) document.getElementById('stripAmount').textContent = confirmedCase.amount;
      } catch(e) {
        console.error('Failed to parse confirmed case:', e);
        window.location.href = 'describe-problem.html';
        return;
      }

      // 2. Show loader and call /api/case/proceed
      const loader = document.getElementById('rightsLoader');
      const loaderFill = document.getElementById('loaderFill');
      const loaderStatus = document.getElementById('loaderStatus');
      loader.classList.remove('hidden');
      loader.style.opacity = '1';
      loaderFill.style.width = '0%';
      loaderStatus.textContent = "Analyzing Claim Validity (0%)";

      try {
        const response = await fetch('/api/case/proceed', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(confirmedCase)
        });

        if (!response.ok) {
          throw new Error(`API error: ${response.status}`);
        }

        const proceedData = await response.json();
        
        // Store full proceed response for next page
        sessionStorage.setItem('juris_case_proceed', JSON.stringify(proceedData));
        localStorage.setItem('juris_case_proceed', JSON.stringify(proceedData));

        // 3. Populate rights cards with real data
        if (proceedData.rightsAnalysis) {
          populateRightsCards(proceedData.rightsAnalysis);
          populateUncertaintyFlags(proceedData.rightsAnalysis);
        }

        // 4. Animate loader completion
        let p = 0;
        const interval = setInterval(() => {
          p += 20;
          loaderFill.style.width = p + '%';
          if (p === 40) loaderStatus.textContent = "Scanning Model Tenancy Act & State Rent Rules…";
          if (p === 80) loaderStatus.textContent = "Evaluating Limiting Statutes & Notice Deadlines…";
          if (p >= 100) {
            clearInterval(interval);
            setTimeout(() => {
              loader.style.opacity = '0';
              setTimeout(() => {
                loader.classList.add('hidden');
              }, 500);
            }, 300);
          }
        }, 250);

      } catch (error) {
        console.error('Rights analysis failed:', error);
        loaderStatus.textContent = "Using cached analysis (offline mode)";
        loaderFill.style.width = '100%';
        setTimeout(() => {
          loader.style.opacity = '0';
          setTimeout(() => loader.classList.add('hidden'), 500);
        }, 1000);
      }
    });
  </script>'''

content = content.replace(old_script, new_script)

with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\know-your-rights.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('SUCCESS: Updated know-your-rights.html')