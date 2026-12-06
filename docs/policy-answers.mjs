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
const policyLanguage = /\b(?:cover(?:ed|s|age)?|payable|reimburs\w*|limit\w*|eligible|entitled|excluded|exclusion|shall|applies|applicable|subject|required|must|deduct\w*|means|up to|upto|schedule|months?|years?|days?)\b/i;
const monetary = /(?:₹|rs\.?|inr)\s*[\d,]+|\d+(?:\.\d+)?\s*%/i;
function passages(text) {
  // Keep punctuation and adjoining qualifications in the evidence displayed.
  const result=[];
  for(let start=0;start<text.length;){
    let end=Math.min(start+520,text.length);
    if(end<text.length){
      const part=text.slice(start,end);
      const last=Math.max(part.lastIndexOf(". "),part.lastIndexOf("; "));
      const space=part.lastIndexOf(" ");
      if(last>200) end=start+last+1;
      else if(space>200)end=start+space;
    }
    result.push({start,end,text:text.slice(start,end)});
    if(end===text.length)break;
    const overlapping=text.indexOf(" ",end-115);
    start=overlapping>=0 && overlapping<end ? overlapping+1 : end;
  }
  return result;
}
// Only simplify tightly scoped statements. Keep exceptions and ambiguous tables in the quotation.
function conciseAnswer(query, text, isStart, isEnd) {
  if (query.found.size === 1 && query.found.has("room") && !query.extra.length &&
      /room rent charges up to the limits as mentioned in the policy schedule/i.test(text)) {
    return "The room-rent clause points to your policy schedule for the limit. Check that schedule for your personal allowance.";
  }
  const clauses=text.split(/(?<=[.!?;])\s+/);
  if(!isStart)clauses.shift();
  if(!isEnd && clauses.length && !/[.!?;]$/.test(clauses.at(-1)))clauses.pop();
  for(const clause of clauses){
    const clean=clause.trim();
    if(clean.length<22 || clean.length>270 || !policyLanguage.test(clean))continue;
    const keys=terms(clean).found;
    if([...query.found].some(key=>!keys.has(key)))continue;
    const words=new Set(normalize(clean).match(/[a-z0-9]+/g)||[]);
    if(query.extra.some(word=>!words.has(word)))continue;
    if(query.found.has("wait") && !/\b(?:\d+\s*(?:days?|months?|years?)|no waiting period)\b/i.test(clean))continue;
    return "The closest wording in your policy is “"+clean+"”";
  }
  return "";
}
export function answerQuestion(question,pages){
  const query=terms(question);
  if(!query.found.size && !query.extra.length)return [];
  const best=[];
  for(const page of pages){
    let winner=null;
    for(const part of passages(page.text)){
      if(!policyLanguage.test(part.text))continue;
      const words=terms(part.text);
      if([...query.found].some(t=>!words.found.has(t)))continue;
      const normalized=normalize(part.text);
      // Preserve specifics (e.g. diabetes or dental implants); a broad topic alone is insufficient.
      const tokens=new Set(normalized.match(/[a-z0-9]+/g)||[]);
      if(query.extra.some(w=>!tokens.has(w)))continue;
      if(!query.found.size && query.extra.length<2)continue;
      if(query.found.has("wait") && !/\b\d+\s*(?:consecutive\s+)?(?:days?|months?|years?)\b|\b(?:no|without|waiv\w*)\s+(?:a\s+)?waiting/i.test(part.text))continue;
      const roomLimit=/room rent(?:al)? (?:charges )?(?:up\s?to|limit|shall|is capped)|room (?:rate|rent) (?:is |of )?(?:₹|rs\.?|inr)/i.test(normalized);
      let score=query.found.size*3+query.extra.length;
      if(query.found.has("room") && roomLimit)score+=12;
      if(query.found.has("room") && /\bpolicy schedule\b/i.test(normalized))score+=2;
      if(monetary.test(part.text))score+=1;
      if(/\b(?:shall|subject to|will cover|not covered|required)\b/i.test(part.text))score+=1;
      const item={page:page.number, text:(part.start?"…":"")+part.text+(part.end<page.text.length?"…":""),score,
        answer:conciseAnswer(query,part.text,part.start===0,part.end===page.text.length)};
      if(!winner || score>winner.score)winner=item;
    }
    if(winner)best.push(winner);
  }
  return best.sort((a,b)=>b.score-a.score || a.page-b.page).slice(0,3);
}
