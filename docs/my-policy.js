import {answerQuestion} from "./policy-answers.mjs";
const byId = id => document.getElementById(id);
const fileInput = byId("file"), status = byId("status"), panel = byId("search-panel");
let parser, task, originalURL, generation = 0, pages = [], hits = [], shown = 0, phrase = "";
try {
  parser = await import("./vendor/pdfjs/pdf.min.mjs");
  parser.GlobalWorkerOptions.workerSrc = new URL("./vendor/pdfjs/pdf.worker.min.mjs", import.meta.url).href;
  fileInput.disabled = false;
  status.textContent = "Ready to open a PDF.";
} catch {
  status.textContent = "This browser could not start the reader. Try an up-to-date browser.";
}
function forget() {
  generation++;
  if (task) { task.destroy().catch(() => {}); task = null; }
  if (originalURL) { URL.revokeObjectURL(originalURL); originalURL = null; }
  byId("question").value=""; byId("qa-result").replaceChildren(); byId("qa-panel").hidden=true;
  pages = []; hits = []; shown = 0; phrase = "";
  byId("query").value = ""; byId("summary").textContent = "";
  byId("results").replaceChildren(); byId("more").hidden = true;
  byId("clear").hidden = true; panel.hidden = true;
}
byId("clear").onclick = () => {
  forget(); fileInput.value = ""; status.textContent = "Document removed. Choose another PDF."; fileInput.focus();
};
function normalize(text) { return text.normalize("NFKC").replace(/\u00ad/g, "").replace(/\s+/g," ").trim(); }
fileInput.onchange = async () => {
  const file = fileInput.files[0];
  forget();
  if (!file) { status.textContent = "Ready to open a PDF."; return; }
  const current = generation;
  byId("clear").hidden = false;
  if (file.size > 25 * 1024 * 1024) { status.textContent = "This file exceeds 25 MB. Choose a smaller PDF."; return; }
  status.textContent = "Opening the document…";
  try {
    const data = new Uint8Array(await file.arrayBuffer());
    if (current !== generation) return;
    const loading = parser.getDocument({data, isEvalSupported:false, useSystemFonts:false, useWasm:false,
      disableFontFace:true, useWorkerFetch:false, enableXfa:false});
    task = loading;
    const doc = await loading.promise;
    if (current !== generation) return;
    const total = doc.numPages;
    if (total > 500) throw Error("PageLimit");
    const extracted = [];
    let unreadable = 0;
    for (let number=1; number<=total; number++) {
      if (current !== generation) return;
      status.textContent = "Reading page " + number + " of " + total + "…";
      const page = await doc.getPage(number);
      let text = "";
      try {
        const content = await page.getTextContent();
        text = normalize(content.items.map(item => item.str || "").join(" "));
      } catch { /* Other pages can still be searched. */ }
      if (text) extracted.push({number,text}); else unreadable++;
      page.cleanup();
    }
    if (current !== generation) return;
    pages = extracted;
    originalURL = URL.createObjectURL(new Blob([file],{type:"application/pdf"}));
    panel.hidden = !pages.length; byId("qa-panel").hidden = !pages.length;
    status.textContent = file.name + " · " + pages.length + " of " + total + " pages searchable." +
      (unreadable ? " Some pages have no readable text. For those pages, use a searchable copy." : "");
  } catch (error) {
    if (current !== generation) return;
    status.textContent = error.name === "PasswordException" ? "This PDF is password-protected. Choose an unlocked copy you are authorized to use." :
      error.message === "PageLimit" ? "This document exceeds 500 pages. Choose a shorter PDF." :
      "This PDF could not be read. Try a valid, unlocked policy PDF.";
  } finally {
    if (current === generation && task) { const finished=task; task=null; await finished.destroy().catch(()=>{}); }
  }
};
function renderMore() {
  const end = Math.min(shown+10,hits.length);
  for (; shown<end; shown++) {
    const {page,index} = hits[shown];
    const article=document.createElement("article"), heading=document.createElement("h3"), link=document.createElement("a");
    link.href=originalURL+"#page="+page.number; link.target="_blank"; link.rel="noopener noreferrer";
    link.textContent="Open PDF page "+page.number; heading.append(link);
    const excerpt=document.createElement("p"), match=document.createElement("mark");
    match.textContent=page.text.slice(index,index+phrase.length);
    const start=Math.max(0,index-100), stop=Math.min(page.text.length,index+phrase.length+160);
    excerpt.append((start?"…":"")+page.text.slice(start,index),match,page.text.slice(index+phrase.length,stop)+(stop<page.text.length?"…":""));
    article.append(heading,excerpt); byId("results").append(article);
  }
  byId("more").hidden=shown>=hits.length;
}
function search() {
  phrase=normalize(byId("query").value);
  hits=[]; shown=0; byId("results").replaceChildren(); byId("more").hidden=true;
  if (!phrase) { byId("summary").textContent="Enter a word or phrase."; return; }
  const query=phrase.toLowerCase();
  for(const page of pages){const index=page.text.toLowerCase().indexOf(query); if(index>=0) hits.push({page,index});}
  byId("summary").textContent=hits.length ? "Found on "+hits.length+" page"+(hits.length===1?"":"s")+"." :
    "No exact text match. Try a shorter term or another spelling. A missing match alone does not establish coverage.";
  renderMore();
}
byId("query").oninput = () => {
  hits = []; shown = 0; phrase = "";
  byId("summary").textContent = "";
  byId("results").replaceChildren();
  byId("more").hidden = true;
};
byId("search").onsubmit = event => {event.preventDefault(); search();};
byId("examples").onclick = event => {if(event.target.tagName==="BUTTON"){byId("query").value=event.target.textContent;search();}};
byId("more").onclick=renderMore;

function askPolicy() {
  const result=byId("qa-result");
  result.replaceChildren();
  const matches=answerQuestion(byId("question").value,pages);
  const lead=document.createElement("p");
  result.append(lead);
  if (!matches.length) {
    lead.textContent="I couldn’t find a clear answer in the searchable pages. Try one benefit at a time, use the wording search below, or check the policy schedule. This alone does not tell you whether a claim is covered.";
    return;
  }
  lead.textContent=matches[0].answer || "I found related wording, but cannot establish a definite answer from it. Check the cited pages, including their exceptions.";
  for(const [i,match] of matches.entries()){
    const section=document.createElement(i===0?"article":"details");
    if(i){const summary=document.createElement("summary");summary.textContent="Another relevant passage · PDF page "+match.page;section.append(summary);}
    const quote=document.createElement("blockquote");quote.textContent=match.text;
    const a=document.createElement("a");a.href=originalURL+"#page="+match.page;a.rel="noopener noreferrer";a.target="_blank";
    a.textContent="Open PDF page "+match.page;section.append(quote,a);result.append(section);
  }
}
byId("qa-form").onsubmit=event=>{event.preventDefault();askPolicy();};
byId("qa-examples").onclick=event=>{if(event.target.tagName==="BUTTON"){byId("question").value=event.target.textContent;askPolicy();}};
byId("question").oninput=()=>byId("qa-result").replaceChildren();
