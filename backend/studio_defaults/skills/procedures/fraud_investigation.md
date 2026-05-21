# Fraud Investigation Procedures

**Skill ID:** fraud-investigation-v1  
**Type:** procedure  
**Version:** 1.0  
**Applicable Standards:** IIA IPPF, ACFE Fraud Examiners Manual, Basel AML/CFT Guidelines  
**Domains:** fraud_audit, forensic_audit, financial_audit  
**Risk Areas:** fraud, misappropriation, financial_crime, bribery, corruption

---

## 1. The Fraud Triangle

Every fraud requires three conditions to be present simultaneously. The absence
of any one element makes fraud significantly less likely. Auditors must assess
all three when evaluating fraud risk.

### 1.1 Incentive / Pressure
The motivation that drives an individual to commit fraud.

**Financial pressures:**
- Personal financial difficulties (excessive debt, medical bills, lifestyle inflation)
- Unmet performance targets linked to bonuses or job security
- Inadequate compensation relative to perceived contribution
- Management pressure to meet earnings targets or loan portfolio quality metrics

**Non-financial pressures:**
- Fear of losing status, position, or respect
- Desire to conceal prior mistakes or unauthorised decisions
- Coercion or threats from external parties (e.g. organised crime)

**Auditor indicators to look for:**
- Staff living visibly beyond their apparent means
- High staff turnover in sensitive financial roles
- Aggressive or unrealistic revenue/lending targets
- Recent significant personal events (divorce, illness, bankruptcy)

---

### 1.2 Opportunity
The circumstances that allow the fraud to occur and go undetected.

**Structural opportunities:**
- Weak or absent segregation of duties
- Excessive access rights not reviewed regularly
- Lack of management oversight or review of transactions
- Overriding of system controls or approval limits
- Poor audit trail — transactions not logged or logs not reviewed
- Physical access to cash, assets, or sensitive documents without controls

**Process opportunities:**
- Manual processes with no system enforcement
- Complex transactions that are difficult to review
- High-volume, low-value transactions that fall below review thresholds
- Vendor or customer relationships managed exclusively by one employee

**Auditor indicators to look for:**
- One individual controls multiple stages of a transaction lifecycle
- Exception reports exist but are not regularly reviewed
- Large numbers of overrides, voids, or reversals with no documented justification
- Access rights unchanged after role changes or promotions

---

### 1.3 Rationalisation
The mental justification the fraudster uses to make their actions acceptable.

**Common rationalisations:**
- "I was only borrowing it and intended to pay it back."
- "The organisation owes me — I have been underpaid for years."
- "Everyone else does it — this is just how things work here."
- "The amount is too small for anyone to notice or care."
- "I was following instructions from management."

**Auditor relevance:**  
Rationalisation cannot be directly observed during an audit. However, it is
often revealed during interviews, whistleblower reports, or in the tone and
culture of the organisation. A culture that tolerates minor policy violations
or rewards results regardless of how they are achieved creates fertile ground
for rationalisation.

---

## 2. Common Fraud Indicators by Category

### 2.1 Procurement and Vendor Fraud
| Indicator | Investigation Step |
|-----------|-------------------|
| Vendor address matches employee's personal address or phone number | Cross-reference vendor master file against employee HR records |
| Vendor created shortly before a large contract award | Check vendor registration date against contract award date |
| Invoices consistently just below approval thresholds (threshold splitting) | Run statistical analysis on invoice amounts vs. approval limits |
| Single-source procurement without documented justification | Review procurement files for waiver approvals |
| Vendor has no physical address, website, or verifiable business history | Conduct vendor due diligence check and request business registration |
| Duplicate invoices with slight variations (different invoice number, same amount) | Run duplicate invoice detection query on the AP ledger |

### 2.2 Payroll Fraud
| Indicator | Investigation Step |
|-----------|-------------------|
| Employees on payroll not appearing in HR system | Reconcile payroll register to HR headcount file |
| Bank account for salary payment changed shortly before payroll run | Review payroll change log for bank account amendments |
| Multiple employees sharing the same bank account number | Query payroll for duplicate account numbers |
| Employee with no leave taken in 24+ months (possible ghost employee cover) | Review leave records for anomalies |
| Payroll processed by the same person who approves it | Assess segregation of duties in payroll process |
| Payroll amounts inconsistent with grade/salary band | Sample payroll entries and verify against approved salary schedule |

### 2.3 Cash and Treasury Fraud
| Indicator | Investigation Step |
|-----------|-------------------|
| Till shortages repeatedly occurring with same teller | Trend analysis of till discrepancies by employee |
| Large round-number transactions at end of month | Review end-of-month transaction patterns for unusual activity |
| Customer complaints about unauthorised debits | Obtain and investigate customer complaint log |
| Journal entries to suspense accounts not cleared within 30 days | Age analysis of suspense account balances |
| Cash refunds processed without original transaction reference | Test refund transactions for supporting documentation |
| Inter-branch transfers not confirmed by receiving branch | Reconcile inter-branch transactions for unconfirmed items |

### 2.4 Loan and Credit Fraud
| Indicator | Investigation Step |
|-----------|-------------------|
| Loan approved by relationship manager for connected party | Check loan register against employee relationship declarations |
| Collateral valuation significantly above market rates | Obtain independent valuation for high-value collateral |
| Loan disbursed to account other than the borrower's | Verify disbursement account ownership |
| Rapid drawdown of credit facility immediately after approval | Review timing of drawdown against approval date |
| Loan repayments made with funds from another facility at same institution | Trace repayment sources to identify circular lending |
| Supporting documents (payslips, financial statements) appear altered | Submit documents to forensic document examination |

### 2.5 Cybercrime and IT-Enabled Fraud
| Indicator | Investigation Step |
|-----------|-------------------|
| System access outside normal working hours with no business justification | Review access logs for after-hours activity |
| Bulk data exports from customer or account databases | Review data export logs for volume anomalies |
| Transactions initiated from unusual IP addresses or geographies | Cross-reference transaction logs with known IP locations |
| Multiple failed login attempts followed by successful access | Review authentication logs for brute-force patterns |
| System configuration changes without a change management ticket | Reconcile system change log against approved change requests |

---

## 3. Evidence Collection Procedures

### 3.1 Principles of Evidence Collection
All evidence collected during a fraud investigation must satisfy four criteria:

1. **Sufficient** — enough evidence to support the conclusion without reasonable doubt.
2. **Reliable** — obtained from authoritative sources with minimal risk of manipulation.
3. **Relevant** — directly related to the allegation under investigation.
4. **Useful** — provides meaningful information in the context of the investigation.

### 3.2 Digital Evidence
- **Preserve before you analyse.** Create forensic images of relevant storage media before any analysis. Do not work from originals.
- Maintain a chain-of-custody log for every piece of digital evidence, recording who collected it, when, and where it is stored.
- Capture system logs, email records, database transaction logs, and audit trails in their native format where possible.
- Record metadata (file creation, modification, and access timestamps) as these may be critical to establishing a timeline.
- For cloud-hosted data, issue a legal hold notice to the service provider before the evidence is auto-deleted.

**Key digital evidence sources in a banking environment:**
- Core banking system transaction logs
- Active Directory authentication and access logs
- Email archives (request legal sign-off before accessing personal email)
- CCTV footage (preserve within the retention window)
- Mobile banking application logs
- SWIFT message archives for correspondent banking fraud

### 3.3 Documentary Evidence
- Obtain originals where possible. If only copies are available, note this in the working papers.
- For documents suspected of alteration, do not mark, annotate, or handle the original — refer to a forensic document examiner.
- Cross-reference documents against independent sources (bank statements vs. internal ledger records).
- Photograph physical evidence such as cash, bearer instruments, or physical assets before they are moved.

### 3.4 Testimonial Evidence
- Interview statements are supporting evidence only — they should corroborate, not replace, documentary evidence.
- All interview summaries must be reviewed and signed by the interviewee within 48 hours of the interview.
- Never conduct a confrontational interview without a HR representative and legal counsel present.
- Record the interview only with explicit written consent of the interviewee. Check local jurisdiction requirements.

### 3.5 Chain of Custody
Every item of evidence must be tracked through the following log:

| Field | Details |
|-------|---------|
| Evidence reference number | Unique identifier assigned at collection |
| Description | What the evidence is |
| Collected by | Full name and role of person who collected it |
| Collection date/time | Exact timestamp |
| Collection location | Physical or digital location |
| Storage location | Where the evidence is held |
| Access log | Every person who accessed the evidence and when |
| Transfer record | If evidence moves, both parties sign and date |

---

## 4. Interview Techniques

### 4.1 Interview Planning
Before conducting any interview in a fraud investigation:
- Review all available documentary evidence to identify gaps the interview should fill.
- Prepare a question plan — open questions first, specific probing questions later.
- Determine the interview objective: information gathering, obtaining an explanation, or obtaining an admission.
- Decide who should be present (HR, legal counsel, note-taker).
- Conduct interviews with witnesses and bystanders before interviewing the subject of the allegation.

### 4.2 Interview Sequence
Interviews should follow this order to prevent contamination of evidence:

1. **Neutral witnesses** — staff who have process knowledge but no apparent involvement.
2. **Potential co-conspirators** — interview separately; never disclose what others have said.
3. **Subject of the allegation** — conduct last, after all evidence is gathered.

### 4.3 Questioning Techniques
**Open questions** (use first to gather narrative):
- "Walk me through your process for approving vendor payments."
- "Tell me what happened on the day the system error was reported."
- "Describe how you normally handle cash refunds."

**Probing questions** (use to clarify or expand):
- "You mentioned the approval was verbal — who gave that approval?"
- "What did you do after you noticed the discrepancy?"
- "Can you show me where that is documented?"

**Closed / confrontation questions** (use last, only with evidence):
- "Our records show this vendor was registered three days before the contract. Can you explain that?"
- Never ask a confrontational question without documentary evidence to support it.

### 4.4 Behavioural Indicators (Use With Caution)
These are indicators, not proof. They must always be corroborated with evidence:
- Unusually detailed memory of routine events / unusually poor memory of specific events
- Providing information that was not asked for (over-explaining)
- Changing story or inconsistencies between statements
- Unusual composure or unusual distress — neither confirms guilt alone
- Requests to know what specific information the investigators hold

### 4.5 Interview Do's and Don'ts
| Do | Do Not |
|---|--------|
| Use an independent note-taker | Conduct a solo interview with the subject |
| Start with rapport-building | Begin with accusations |
| Let the interviewee speak at length | Interrupt or finish sentences |
| Document verbatim quotes | Paraphrase and present it as a quote |
| Advise the interviewee of the nature of the meeting | Deceive about the purpose |
| Provide a copy of the summary for their review | Withhold the summary |

---

## 5. Reporting Requirements

### 5.1 Escalation Thresholds
Fraud findings must be escalated based on the following thresholds. **These are minimums — escalate earlier when in doubt.**

| Severity | Criteria | Escalation Path | Timeframe |
|----------|----------|-----------------|-----------|
| **Critical** | Confirmed fraud above regulatory reporting threshold; systemic control failure; regulatory breach | Audit Head → Board Audit Committee → Regulators (BoG/CBN) | Within 24 hours |
| **High** | Fraud confirmed or highly probable; single perpetrator; material financial loss | Audit Head → CEO/CFO → Legal | Within 48 hours |
| **Medium** | Irregularity identified; further investigation required; control weakness enabling fraud | Audit Head → Line Management | Within 5 business days |
| **Low** | Minor policy breach; no financial loss; no evidence of intent | Line Management | Standard reporting cycle |

### 5.2 Regulatory Reporting Obligations
For Ecobank operations, the following regulatory reporting obligations apply:

- **Bank of Ghana:** Report confirmed fraud above GHS 10,000 to the Banking Supervision Department within 48 hours.
- **Central Bank of Nigeria (CBN):** Report confirmed fraud to the Financial Intelligence Unit (NFIU) in accordance with EFCC Act and CBN AML/CFT Manual.
- **FATF / AML:** File Suspicious Activity Reports (SAR) with the Financial Intelligence Centre for transactions meeting AML/CFT red flag criteria.
- **NDPC Ghana:** Report data breaches resulting from fraud (e.g. unauthorised access to customer PII) within 72 hours.

### 5.3 Fraud Investigation Report Structure
All final investigation reports must contain the following sections:

1. **Executive Summary** — allegation, investigation scope, key findings, and conclusion in no more than one page.
2. **Background** — context, how the allegation arose, and investigation mandate.
3. **Methodology** — sources reviewed, interviews conducted, analytical techniques applied.
4. **Findings** — each finding presented with: description, supporting evidence, financial impact (quantified where possible), and period of occurrence.
5. **Root Cause Analysis** — why the fraud was possible (control failures, cultural factors, process gaps).
6. **Recommendations** — specific, actionable controls to prevent recurrence, with assigned owners and deadlines.
7. **Appendices** — evidence index, interview schedule, financial calculations.

### 5.4 Confidentiality and Legal Privilege
- Do not disclose the existence or findings of a fraud investigation to any party outside the investigation team without authorisation from Legal and the Audit Head.
- All investigation working papers should be marked **CONFIDENTIAL — LEGALLY PRIVILEGED** and stored in a restricted access location.
- Consider conducting sensitive investigations under legal privilege by engaging external legal counsel to direct the investigation.
- Preserve all evidence in anticipation of potential criminal prosecution or civil proceedings.

---

## 6. Agent Usage Notes

When analysing documents or data for fraud indicators, follow this sequence:

1. **Map to the Fraud Triangle first** — identify which elements are present before concluding fraud risk.
2. **Quantify where possible** — express findings in financial terms. "Transactions totalling GHS 450,000 bypassed the dual-authorisation control" is more actionable than "dual authorisation was bypassed."
3. **Distinguish confirmed fraud from indicators** — use precise language: "indicators of potential fraud" vs. "confirmed fraud." Never upgrade a finding without evidence.
4. **Cross-reference findings** — a single anomaly may be an error. Multiple corroborating anomalies constitute a fraud indicator pattern.
5. **Flag urgent escalation triggers** — if any Critical escalation threshold is met, flag it in the first line of your output before the detailed analysis.
