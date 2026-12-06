// Run from the repository root with Playwright available to Node.
// Set POLICYTRAP_BASE_URL to test an existing deployment, or serve docs/ locally first.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {chromium} = require("playwright");
const path = require("node:path");

function samplePDF(lines) {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [" + lines.map((_,i) => (4+2*i)+" 0 R").join(" ") + "] /Count "+lines.length+" >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
  ];
  for (const [i,line] of lines.entries()) {
    objects.push("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents "+(5+2*i)+" 0 R >>");
    const stream="BT /F1 10 Tf 30 700 Td ("+line+") Tj ET";
    objects.push("<< /Length "+stream.length+" >>\nstream\n"+stream+"\nendstream");
  }
  let pdf="%PDF-1.4\n";
  const offsets=[0];
  objects.forEach((obj,i)=>{offsets.push(pdf.length);pdf+=(i+1)+" 0 obj\n"+obj+"\nendobj\n"});
  const start=pdf.length;
  pdf+="xref\n0 "+offsets.length+"\n0000000000 65535 f \n";
  pdf+=offsets.slice(1).map(x=>String(x).padStart(10,"0")+" 00000 n \n").join("");
  pdf+="trailer\n<< /Size "+offsets.length+" /Root 1 0 R >>\nstartxref\n"+start+"\n%%EOF";
  return {name:"sample.pdf",mimeType:"application/pdf",buffer:Buffer.from(pdf)};
}

test("public guide, plan comparison and private policy reader", {timeout:150000},async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || undefined});
  try {
    const page=await browser.newPage({viewport:{width:360,height:800}});
    const errors=[];
    page.on("pageerror",error=>errors.push(error.message));
    const base=process.env.POLICYTRAP_BASE_URL || "http://127.0.0.1:8000/";
    const response=await page.goto(base);
    assert.equal(response.status(),200);
    const noOverflow=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await noOverflow();
    for(const [rate,total,cut,payout] of [["10000","1,00,000","40,000","60,000"],["7500","95,000","25,000","70,000"],["5000","90,000","0","90,000"],["4000","88,000","0","88,000"]]){
      await page.locator("#rate").selectOption(rate);
      const amounts=(await page.locator("#totals strong").allTextContents()).map(t=>t.replace(/[^\d,]/g,""));
      // Each prorated bill line rounds separately; use the amounts from the calculator fixture.
      assert.deepEqual(amounts,[total,cut,payout]);
    }
    await page.getByRole("button",{name:"Does ICU count?"}).click();
    assert.match(await page.locator("#answer").innerText(),/Intensive care/);
    await page.locator("#question").fill("Does this cover dental treatment?");
    assert.equal(await page.locator("#answer").innerText(),"");
    await page.locator("#ask button").click();
    assert.match(await page.locator("#answer").innerText(),/couldn’t match/);
    await page.locator("#model-panel summary").click();
    await page.route("**/policy-model.js",route=>route.abort());
    await page.locator("#model-run").click();
    await page.waitForFunction(()=>document.querySelector("#model-status").textContent.includes("could not run"));
    await page.getByRole("button",{name:"What about blood tests?"}).click();
    assert.equal(await page.locator("#model-status").innerText(),"");
    await page.locator("#compare-link").click();
    for(const [age,expected] of [["60",1],["61",2],["75",2],["76",1]]){
      await page.locator("#age").fill(age);await page.locator("#room").selectOption("private");
      await page.locator("#cover").selectOption("15");await page.locator("#compare button").click();
      assert.equal(await page.locator("article:not(.miss)").count(),expected);
    }
    await noOverflow();
    await page.locator("#age").fill("17");await page.locator("#compare button").click();
    assert.equal(await page.locator("article").count(),0);
    await page.getByRole("link",{name:"Read my policy"}).click();
    await page.waitForFunction(()=>!document.querySelector("#file").disabled);
    const requests=[];
    page.context().on("request",r=>requests.push([r.method(),r.url(),r.postData()]));
    const choose=async file=>{
      await page.locator("#file").setInputFiles(file);
      await page.waitForFunction(()=>!document.querySelector("#search-panel").hidden && document.querySelector("#status").textContent.includes("searchable"));
    };
    const ask=async question=>{
      await page.locator("#question").fill(question);await page.locator("#qa-form button").click();
      return await page.locator("#qa-result").innerText();
    };
    await choose(path.resolve("data/raw_pdfs/icici_complete_health.pdf"));
    assert.match(await ask("What is my room rent limit?"),/policy schedule/i);
    assert.match(await page.locator("#qa-result a").first().getAttribute("href"),/^blob:.*#page=5$/);
    await page.getByRole("button",{name:"Room rent",exact:true}).click();
    assert.ok(await page.locator('#results a[href$="#page=5"]').count());
    await page.locator("#query").fill("absent test phrase");
    assert.equal(await page.locator("#results article").count(),0);
    await page.locator("#search button").click();assert.match(await page.locator("#summary").innerText(),/No exact/);
    await choose(samplePDF(["Maternity is covered. Dental costs have a waiting period of 24 months.","Maternity expenses have a waiting period of 12 months."]));
    assert.equal(await page.locator("#qa-result").innerText(),"");
    assert.match(await ask("How long is the waiting period for maternity?"),/12 months/);
    assert.match(await page.locator("#qa-result a").first().getAttribute("href"),/#page=2$/);
    assert.doesNotMatch(await page.locator("#qa-result").innerText(),/24 months/);
    assert.match(await ask("What is my room rent limit?"),/couldn’t find/);
    await noOverflow();
    await page.locator("#clear").click();
    assert.ok(await page.locator("#qa-panel").isHidden());
    assert.equal(await page.locator("#qa-result").innerText(),"");
    await page.locator("#file").setInputFiles(samplePDF([""]));
    await page.waitForFunction(()=>document.querySelector("#status").textContent.includes("0 of 1"));
    assert.ok(await page.locator("#search-panel").isHidden());
    await page.locator("#file").setInputFiles({name:"broken.pdf",mimeType:"application/pdf",buffer:Buffer.from("invalid")});
    await page.waitForFunction(()=>document.querySelector("#status").textContent.includes("could not be read"));
    for(const [method,url,body] of requests.filter(([,url])=>/^https?:/.test(url))){
      assert.equal(method,"GET");assert.equal(body,null);
      assert.ok(new URL(url).pathname.endsWith("/vendor/pdfjs/pdf.worker.min.mjs"),url);
    }
    assert.deepEqual(errors,[]);
  } finally {await browser.close()}
});