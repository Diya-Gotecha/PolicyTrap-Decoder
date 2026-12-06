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
