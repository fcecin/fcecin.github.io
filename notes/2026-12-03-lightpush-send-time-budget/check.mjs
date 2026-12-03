// Checks that the model of the device gives the last event of each measured send.
import { readFileSync, readdirSync } from "node:fs";
import "./model.js";

const LIMIT = 0.1; // seconds
let bad = 0, count = 0, largest = 0;
for (const name of readdirSync(new URL("./evidence/", import.meta.url)).filter((n) => /^sweep.*\.json$/.test(n)).sort()) {
  const { cells } = JSON.parse(readFileSync(new URL("./evidence/" + name, import.meta.url)));
  for (const c of cells) {
    const s = globalThis.sendBudget.model({ age: c.age, dial: c.dial, reply: c.reply, tau: c.tau, one: false });
    const d = Math.abs(s.at - c.at);
    count++;
    largest = Math.max(largest, d);
    if (s.event !== c.event || d > LIMIT) {
      bad++;
      console.log(`DIFFERENT ${name} series ${c.series} age ${c.age} dial ${c.dial} reply ${c.reply}: measured ${c.event} at ${c.at}, model ${s.event} at ${s.at.toFixed(2)}`);
    }
  }
}
console.log(`${count - bad} of ${count} measured sends agree with the model. Largest difference ${largest.toFixed(2)} s, limit ${LIMIT} s.`);
process.exit(bad ? 1 : 0);
