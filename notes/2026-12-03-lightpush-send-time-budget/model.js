// The time budget of a lightpush send. This file has no page code, so that a script can check it.
// Each time is in seconds. `reply` is null when the first peer never replies.
(function (root) {
  "use strict";
  const K = { window: 15, dial: 10, request: 10, tick: 1 };
  const f1 = (v) => v.toFixed(1);

  function model(p) {
    const s = { steps: [`The first attempt starts when the message is ${f1(p.age)} s old.`] };
    let end1;
    if (p.dial >= K.dial) {
      s.dialEnd = p.age + K.dial;
      s.dialFailed = true;
      end1 = s.dialEnd;
      s.steps.push(`The dial reaches its limit of ${K.dial} s and fails at ${f1(end1)} s.`);
    } else {
      s.dialEnd = p.age + p.dial;
      // `one` is option 2 of the note: one limit for the dial and the request together.
      const limit = p.one ? K.dial - p.dial : K.request;
      s.steps.push(`The dial ends at ${f1(s.dialEnd)} s.`);
      if (p.reply !== null && p.reply < limit) {
        s.event = "Propagated"; s.via = "first"; s.at = s.dialEnd + p.reply; s.requestEnd = s.at;
        s.steps.push(`The first peer replies at ${f1(s.at)} s.`);
        if (s.at > K.window) s.steps.push("The window ended before the reply. The window limits only the start of an attempt, so the send propagates.");
        return s;
      }
      end1 = s.dialEnd + limit;
      s.requestEnd = end1;
      s.steps.push(`The request gets no reply in ${f1(limit)} s and ends at ${f1(end1)} s.`);
    }
    s.end1 = end1;
    if (end1 > K.window) {
      s.event = "Error"; s.at = end1;
      s.steps.push(`The message is older than ${K.window} s, so the send fails.`);
      return s;
    }
    let t2 = p.age + p.tau;
    while (t2 < end1 - 1e-9) t2 += K.tick;
    s.tick = t2; s.at = t2;
    if (t2 > K.window + 1e-9) {
      s.event = "Error";
      s.steps.push(`The next retry tick comes at ${f1(t2)} s. The message is older than ${K.window} s, so the send fails.`);
      return s;
    }
    s.event = "Propagated"; s.via = "second";
    s.steps.push(`The next retry tick comes at ${f1(t2)} s. The second attempt goes to the second peer, which replies at once.`);
    return s;
  }

  root.sendBudget = { K, model };
})(globalThis);
