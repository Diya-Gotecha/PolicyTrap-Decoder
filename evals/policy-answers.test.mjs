import test from "node:test";
import assert from "node:assert/strict";
import { answerQuestion } from "../docs/policy-answers.mjs";

test("a pregnancy question retrieves the waiting period from this document only", () => {
  const question = "How long do I have to wait for pregnancy?";
  for (const [page, months] of [[2, 24], [1, 36]]) {
    const text = "Maternity treatment is covered after a waiting period of " + months + " months.";
    const [hit] = answerQuestion(question, [{number:page, text}]);
    assert.equal(hit.page, page);
    assert.ok(hit.answer.includes(text));
  }
});

test("an unrelated waiting period cannot establish a dental waiting period", () => {
  assert.deepEqual(answerQuestion("How long do I have to wait for dental treatment?",
    [{number:1, text:"Maternity treatment is covered after a waiting period of 24 months."}]), []);
});

test("a reference to the policy schedule does not invent a room allowance", () => {
  const [hit] = answerQuestion("What is my room rent limit?", [{number:5,
    text:"Room Rent charges up to the limits as mentioned in the Policy Schedule."}]);
  assert.equal(hit.page, 5);
  assert.match(hit.answer, /policy schedule/);
  assert.doesNotMatch(hit.answer, /[0-9]/);
});


test("maternity and a dental waiting period in neighbouring clauses do not combine", () => {
  const matches = answerQuestion("How long is the waiting period for maternity?", [
    {number:1,text:"Maternity benefits are payable. Dental costs have a waiting period of 36 months."},
    {number:8,text:"Maternity expenses have a waiting period of 12 months."},
  ]);
  assert.deepEqual(matches.map(hit=>hit.page), [8]);
  assert.match(matches[0].answer, /12 months/);
});

test("an amount for another service cannot answer a room-rent limit", () => {
  assert.deepEqual(answerQuestion("How much is my room limit?", [{number:1,
    text:"Room rent is covered under this policy; dental care is capped at INR 5000."}]), []);
});

test("preserves currency abbreviations and the full per-day condition", () => {
  const [match]=answerQuestion("What is my room limit?", [{number:2,
    text:"Room rent is capped at Rs. 5000 per day."}]);
  assert.match(match.answer, /Rs\. 5000 per day/);
});

test("includes a semicolon exception and a following qualifying sentence", () => {
  for (const text of [
    "Dental treatment is covered; except for elective procedures.",
    "Dental treatment is covered. However, elective procedures are excluded.",
  ]) {
    const [match]=answerQuestion("Is dental treatment covered?", [{number:2,text}]);
    assert.ok(match.answer.includes(text));
  }
});

test("unfocused questions abstain and unrelated amounts cannot outrank evidence", () => {
  const pages=[{number:3,text:"The hospital is covered. Dental care is capped at INR 7000."}];
  assert.deepEqual(answerQuestion("How much can I get?",pages),[]);
  assert.deepEqual(answerQuestion("What is my ambulance allowance?",pages),[]);
});
