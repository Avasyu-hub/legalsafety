with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\describe-problem.html', 'r', encoding='utf-8') as f:
    content = f.read()

old_code = '''Processing & Legal DNA Generation Simulation
    function startAnalysis() {
      document.getElementById('intakeSection').classList.add('hidden');
      document.getElementById('processingSection').classList.remove('hidden');
      window.scrollTo({ top: 0, behavior: 'smooth' });

      const text = document.getElementById('problemText').value;

      // Intelligent detection based on input
      const lower = text.toLowerCase();
      let disputeTitle = "Tenancy Dispute & Security Deposit Recovery";
      let claimant = "Tenant (Individual)";
      let respondent = "Landlord / Property Owner";
      let amount = "₹20,000";
      let forum = "Rent Authority / Consumer Forum";
      let status = "Deposit withheld for 2+ months after vacating";

      const numbers = text.match(/₹?\s?([0-9,]+)/);
      if (numbers && numbers[1]) {
        amount = '₹' + numbers[1];
      }

      if (lower.includes('abuse') || lower.includes('domestic') || lower.includes('violence') || lower.includes('beaten') || lower.includes('threat') || lower.includes('hit') || lower.includes('harass') || lower.includes('मारपीट') || lower.includes('अत्याचार') || lower.includes('নির্যাতন')) {
        // Automatic AI Survivor Switch
        sessionStorage.setItem('is_survivor_mode', 'true');
        setTimeout(() => {
          window.location.replace('survivor-vault.html?mode=survivor');
        }, 1200);
        return;
      }

      if (lower.includes('salary') || lower.includes('company') || lower.includes('work') || lower.includes('नौकरी') || lower.includes('বেতন')) {
        disputeTitle = "Unpaid Wage & Employment Redressal";
        claimant = "Employee / Consultant";
        respondent = "Employer / Private Ltd.";
        forum = "Labor Commissioner / Civil Court";
        status = "Pending salary payout with withheld documentation";
      } else if (lower.includes('scam') || lower.includes('fraud') || lower.includes('police') || lower.includes('notice') || lower.includes('धोखा') || lower.includes('জালিয়াতি')) {
        disputeTitle = "Unauthorized Extortion / Cyber Fraud Defense";
        claimant = "Target Citizen";
        respondent = "Unknown Impersonator / Entity";
        forum = "Cyber Crime Cell / Police";
        status = "Emergency 72-hour zero liability reporting window";
      } else if (lower.includes('product') || lower.includes('warranty') || lower.includes('seller') || lower.includes('defect') || lower.includes('खराब')) {
        disputeTitle = "Consumer Protection & Defective Product Claim";
        claimant = "Consumer / Buyer";
        respondent = "Seller / Manufacturer";
        forum = "District Consumer Redressal Commission";
        status = "Refusal of warranty replacement within guarantee period";
      }

      const caseId = "JP-" + Math.floor(100000 + Math.random() * 900000);

      setTimeout(() => {
        document.getElementById('stepTitle').textContent = "Identifying legal issue & jurisdiction...";
        document.getElementById('pipe2').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
        document.getElementById('pipe2').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>2. Identified Dispute Category & Forum</span>`;
      }, 1000);

      setTimeout(() => {
        document.getElementById('stepTitle').textContent = "Extracting monetary claim and parties...";
        document.getElementById('pipe3').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
        document.getElementById('pipe3').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>3. Parties, Dates & Monetary Values Mapped</span>`;
      }, 2000);

      setTimeout(() => {
        document.getElementById('stepTitle').textContent = "Checking missing exhibits & next steps...";
        document.getElementById('pipe4').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
        document.getElementById('pipe4').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>4. Legal DNA Profile Built</span>`;
      }, 3000);

      setTimeout(() => {
        // Save extracted facts to session storage & local storage
        const extractedCase = {
          caseId: caseId,
          disputeTitle: disputeTitle,
          disputeType: disputeTitle,
          claimant: claimant,
          respondent: respondent,
          amount: amount,
          forum: forum,
          status: status,
          rawStory: text,
          createdAt: new Date().toISOString()
        };
        sessionStorage.setItem('juris_temp_case', JSON.stringify(extractedCase));
        localStorage.setItem('juris_temp_case', JSON.stringify(extractedCase));

        // Route straight to Legal DNA confirmation checkpoint (No login check)
        window.location.href = "legal-dna.html";
      }, 3600);
    }'''

new_code = '''Real API Integration - Legal DNA Pipeline
    let extractedCaseData = null;
    let missingDataQuestions = [];

    async function startAnalysis() {
      const text = document.getElementById('problemText').value.trim();
      if (!text || text.split(/\\s+/).length < 3) return;

      // Check for survivor mode keywords
      const lower = text.toLowerCase();
      if (lower.includes('abuse') || lower.includes('domestic') || lower.includes('violence') || lower.includes('beaten') || lower.includes('threat') || lower.includes('hit') || lower.includes('harass') || lower.includes('मारपीट') || lower.includes('अत्याचार') || lower.includes('নির্যাতন')) {
        sessionStorage.setItem('is_survivor_mode', 'true');
        window.location.replace('survivor-vault.html?mode=survivor');
        return;
      }

      document.getElementById('intakeSection').classList.add('hidden');
      document.getElementById('processingSection').classList.remove('hidden');
      window.scrollTo({ top: 0, behavior: 'smooth' });

      // Update pipeline UI
      document.getElementById('stepTitle').textContent = "Reading your story & extracting Legal DNA...";
      document.getElementById('pipe1').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
      document.getElementById('pipe1').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>1. Reading unstructured description</span>`;

      try {
        // Call /api/legal-dna/text
        const response = await fetch('/api/legal-dna/text', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ userStory: text, language: currentLang })
        });

        if (!response.ok) {
          throw new Error(`API error: ${response.status}`);
        }

        const data = await response.json();
        extractedCaseData = data.extractedCase;
        missingDataQuestions = data.missingData || [];

        // Update pipeline steps
        document.getElementById('stepTitle').textContent = "Identifying dispute category & jurisdiction...";
        document.getElementById('pipe2').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
        document.getElementById('pipe2').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>2. Identified Dispute Category & Forum</span>`;

        await new Promise(r => setTimeout(r, 500));

        document.getElementById('stepTitle').textContent = "Extracting timeline, monetary claims & parties...";
        document.getElementById('pipe3').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
        document.getElementById('pipe3').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>3. Parties, Dates & Monetary Values Mapped</span>`;

        await new Promise(r => setTimeout(r, 500));

        document.getElementById('stepTitle').textContent = "Checking critical unknowns & missing exhibits...";
        document.getElementById('pipe4').className = "flex items-center gap-3 text-xs font-semibold text-primary-container";
        document.getElementById('pipe4').innerHTML = `<span class="material-symbols-outlined text-base text-emerald-600">check_circle</span><span>4. Legal DNA Profile Built</span>`;

        await new Promise(r => setTimeout(r, 500));

        // Hide processing, show missing data section if questions exist, else confirm directly
        document.getElementById('processingSection').classList.add('hidden');
        
        if (missingDataQuestions.length > 0) {
          document.getElementById('intakeSection').classList.remove('hidden');
          renderMissingDataQuestions(missingDataQuestions);
          document.getElementById('missingDataSection').classList.remove('hidden');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        } else {
          // No missing data, confirm directly
          await confirmMissingData();
        }

      } catch (error) {
        console.error('Legal DNA extraction failed:', error);
        document.getElementById('processingSection').classList.add('hidden');
        document.getElementById('intakeSection').classList.remove('hidden');
        alert('Failed to analyze your story. Please try again.');
      }
    }

    function renderMissingDataQuestions(questions) {
      const container = document.getElementById('missingDataQuestions');
      container.innerHTML = '';
      
      questions.forEach((q, index) => {
        const div = document.createElement('div');
        div.className = 'p-3 bg-white/80 rounded-lg border border-amber-200 space-y-2';
        div.innerHTML = `
          <label class="font-medium text-primary-container text-xs block">${index + 1}. ${q.question}</label>
          <div class="space-y-1" id="missingDataAnswers_${index}">
            ${q.options.map((opt, optIndex) => `
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="radio" name="missingData_${index}" value="${opt.value}" class="w-4 h-4 text-tertiary border-tertiary-brass focus:ring-tertiary" ${optIndex === 0 ? 'checked' : ''}>
                <span class="text-xs text-secondary">${opt.label}</span>
              </label>
            `).join('')}
            ${q.type === 'text' ? `
              <input type="text" name="missingData_${index}" placeholder="${q.placeholder || 'Enter details...'}" class="w-full px-3 py-2 text-xs border border-outline-variant/40 rounded-lg focus:border-tertiary focus:outline-none bg-white">
            ` : ''}
          </div>
        `;
        container.appendChild(div);
      });
    }

    function getMissingDataAnswers() {
      const answers = {};
      missingDataQuestions.forEach((q, index) => {
        const radios = document.querySelectorAll(`input[name="missingData_${index}"]:checked`);
        const textInput = document.querySelector(`input[name="missingData_${index}"][type="text"]`);
        if (radios.length > 0) {
          answers[q.key] = radios[0].value;
        } else if (textInput && textInput.value.trim()) {
          answers[q.key] = textInput.value.trim();
        }
      });
      return answers;
    }

    async function confirmMissingData() {
      const answers = getMissingDataAnswers();
      
      document.getElementById('missingDataSection').classList.add('hidden');
      document.getElementById('processingSection').classList.remove('hidden');
      document.getElementById('stepTitle').textContent = "Confirming your Legal DNA profile...";
      window.scrollTo({ top: 0, behavior: 'smooth' });

      try {
        // Call /api/legal-dna/confirm
        const response = await fetch('/api/legal-dna/confirm', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ extractedCase: extractedCaseData, missingDataAnswers: answers })
        });

        if (!response.ok) {
          throw new Error(`API error: ${response.status}`);
        }

        const confirmedCase = await response.json();
        
        // Store confirmed case for next page
        sessionStorage.setItem('juris_confirmed_case', JSON.stringify(confirmedCase));
        localStorage.setItem('juris_confirmed_case', JSON.stringify(confirmedCase));

        // Navigate to know-your-rights.html
        window.location.href = "know-your-rights.html";

      } catch (error) {
        console.error('Confirmation failed:', error);
        document.getElementById('processingSection').classList.add('hidden');
        document.getElementById('missingDataSection').classList.remove('hidden');
        alert('Failed to confirm your case. Please try again.');
      }
    }

    function skipMissingData() {
      // Confirm with empty answers
      confirmMissingData();
    }'''

if old_code in content:
    content = content.replace(old_code, new_code)
    with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\describe-problem.html', 'w', encoding='utf-8') as f:
        f.write(content)
    print('SUCCESS: Replaced startAnalysis function')
else:
    print('FAILED: Could not find old code')
    idx = content.find('Processing & Legal DNA Generation Simulation')
    if idx >= 0:
        print('Found at index:', idx)
        # print first 100 chars of what we're looking for
        print(repr(content[idx:idx+100]))