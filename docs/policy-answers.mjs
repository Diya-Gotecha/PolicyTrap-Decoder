// Extractive English Q&A. Every passage is sliced from one page of the selected PDF.
const concepts = [
  ["room", /\b(room(?:s| rent)?|hospital accommodation|hospital bed)\b/gi],
  ["wait", /\b(wait(?:ing)?(?: period)?|how (?:soon|long)|how many months)\b/gi],
  ["existing", /\b(pre[\s-]?existing(?: diseases?| conditions?)?|already (?:had|have)|before (?:i (?:joined|bought)|the policy started))\b/gi],
  ["pregnancy", /\b(maternity|pregnan(?:t|cy)|childbirth|giving birth|having a baby)\b/gi],
  ["dental", /\b(dent(?:al|ist)|teeth|tooth)\b/gi],
  ["copay", /\b(co[\s-]?pay(?:ment)?|share of the (?:bill|cost)|pay a share)\b/gi],
  ["deductible", /\b(deductible|pay (?:myself |out of pocket )?before)\b/gi],
  ["icu", /\b(icu|intensive care|critical care unit)\b/gi],
  ["diagnostics", /\b(diagnostic[s]?|blood tests?|lab tests?|investigations?)\b/gi],
  ["pharmacy", /\b(pharmacy|medicin(?:e|es)|medications?|drugs?)\b/gi],
  ["ambulance", /\b(ambulances?)\b/gi],
  ["renew", /\b(renew(?:al|ing)?|grace period)\b/gi],
  ["exclusions", /\b(exclusions?|excluded|never covers?|not covered|won't (?:pay for|cover))\b/gi],
  ["claimdocs", /\b(claim documents?|documents?|paperwork|receipts?)\b/gi],
  ["cashless", /\b(cashless|without paying upfront)\b/gi],
];
const ordinary = new Set(("a an the my our me we us i it what which when where who how can could would should do does is are will am be and or of to from for at on in by with much many any if this that about under there per daily day days hospital policy insurance insurer cover covers covered coverage pay paid paying bill cost costs money fees charges allowed allowance limit limits entitled entitlement capped cap get have need needed tell please you say says show find check before after lodge make claim submit file as has time long").split(" "));
function normalize(text) {
  return text.normalize("NFKC").toLowerCase().replace(/[’‘]/g,"'").replace(/[‐‑–—]/g,"-");
}
function terms(text) {
  const found = new Set();
  let rest = normalize(text);
  for (const [key,pattern] of concepts) {
    rest = rest.replace(pattern, () => { found.add(key); return " "; });
  }
  const extra = (rest.match(/[a-z0-9]+/g) || []).filter(word=>!ordinary.has(word));
  return {found, extra:[...new Set(extra)]};
}
const policyLanguage = /\b(?:cover(?:ed|s|age)?|payable|reimburs\w*|limit\w*|cap(?:ped)?|eligible|entitled|excluded|exclusion|shall|applies|applicable|subject|required|must|deduct\w*|means|up\s?to|schedule|months?|years?|days?)\b/i;
const amountEvidence = /(?:₹|rs\.?|inr|rupees?)\s*[\d,]+|\b[\d,.]+\s*(?:%|percent\b|per cent\b|rupees?\b|lakhs?\b|crores?\b)|\b(?:no|without (?:a |any )?)\s*(?:limit|cap|co-?payment|deductible)\b|\b(?:at actuals|actual expenses|unlimited|schedule of benefits|policy schedule)\b/i;
const waitingEvidence = /\b\d+\s*(?:consecutive\s+)?(?:days?|months?|years?)\b|\b(?:no|without|waived?)\s+(?:a\s+)?waiting|\bwaiting period\s+(?:is\s+)?(?:waived|does not apply)/i;
const qualification = /^(?:however|but|except|unless|provided|subject to|only if|this (?:does not|excludes|applies only)|excluding|nevertheless)\b/i;
const roomSchedule = /\broom rent charges up to the limits as mentioned in the policy schedule\b/i;

function clauses(text) {
  // A PDF often flattens table rows and headings. Keep long unpunctuated material
  // as supporting evidence, and never turn a clipped fragment into a short answer.
  const units = [];
  let start = 0;
  for (const boundary of text.matchAll(/[.!?]\s+/g)) {
    const end = boundary.index + 1;
    if (/(?:\b(?:rs|mr|mrs|dr|no|sec|cl)|\b[a-z]|\b[ivx]{1,5})\.$/i.test(text.slice(Math.max(start,end-8),end))) continue;
    units.push({start, end});
    start = boundary.index + boundary[0].length;
  }
  if (start < text.length) units.push({start, end:text.length});
  return units;
}

function evaluate(text, query, needsAmount) {
  const normalized = normalize(text);
  const found = terms(normalized).found;
  if (!policyLanguage.test(normalized) || [...query.found].some(key => !found.has(key))) return 0;
  const words = new Set(normalized.match(/[a-z0-9]+/g) || []);
  if (query.extra.some(word => !words.has(word))) return 0;
  if (query.found.has("wait") && !waitingEvidence.test(normalized)) return 0;
  if (needsAmount && !amountEvidence.test(normalized)) return 0;
  let score = 1;
  if (query.found.has("room") && roomSchedule.test(normalized)) score += 8;
  if (query.found.has("wait") && waitingEvidence.test(normalized)) score += 3;
  if (/\b(?:shall|must|not covered|payable|is capped|required)\b/i.test(normalized)) score++;
  return score;
}

function* evidenceWindows(clause) {
  for (const match of clause.matchAll(/[^;]+/g)) {
    const segment = match[0];
    for (let offset = 0; offset < segment.length; offset += 420) {
      yield {text: segment.slice(offset, offset + 520), start: match.index + offset};
      if (offset + 520 >= segment.length) break;
    }
  }
}

function qualifiesPrevious(sentence, query) {
  if (qualification.test(sentence)) return true;
  if (!/\b(?:except|excluded|not covered|only|unless)\b/i.test(sentence)) return false;
  const mentioned = terms(sentence).found;
  return [...query.found].some(key => mentioned.has(key));
}

function makeResult(page, units, index, window, query, score) {
  const unit = units[index];
  let end = unit.end;
  for (let next = index + 1; next < units.length; next++) {
    const candidate = units[next];
    if (!qualifiesPrevious(page.text.slice(candidate.start, candidate.end), query)) break;
    end = candidate.end;
    // Never turn a truncated chain of qualifying clauses into a short answer.
    if (end - unit.start > 650) break;
  }

  const full = page.text.slice(unit.start, end);
  const start = full.length <= 650 ? 0 : Math.max(0, window.start - 30);
  const excerpt = full.slice(start, start + 650);
  const text = (start ? "…" : "") + excerpt + (start + excerpt.length < full.length ? "…" : "");
  let answer = "";
  const plainRoomQuestion = query.found.size === 1 && query.found.has("room") && !query.extra.length;
  if (plainRoomQuestion && roomSchedule.test(window.text) && end === unit.end &&
      !/\b(?:except|unless|however|not applicable)\b/i.test(window.text)) {
    answer = "The room-rent clause points to your policy schedule for the limit. Check that schedule for your personal allowance.";
  } else if (full.length <= 360) {
    answer = "The closest wording in your policy is “" + full + "”";
  }
  return {page: page.number, text, score: score + (answer ? 2 : 0), answer};
}

export function answerQuestion(question, pages) {
  const query = terms(question);
  if (!query.found.size && query.extra.length < 2) return [];
  const asksAmount = /\b(?:how much|limit|cap|allowance|what (?:amount|percentage))\b/i.test(question);
  const needsAmount = asksAmount && !query.found.has("wait");
  const results = [];
  for (const page of pages) {
    const units = clauses(page.text);
    let winner;
    for (const [index, unit] of units.entries()) {
      const clause = page.text.slice(unit.start, unit.end);
      for (const window of evidenceWindows(clause)) {
        const score = evaluate(window.text, query, needsAmount);
        if (!score || (winner && score + 2 <= winner.score)) continue;
        const hit = makeResult(page, units, index, window, query, score);
        if (!winner || hit.score > winner.score) winner = hit;
      }
    }
    if (winner) results.push(winner);
  }
  return results.sort((a, b) => b.score - a.score || a.page - b.page).slice(0, 3);
}
