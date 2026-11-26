// Run with: npm test   (uses Node's built-in test runner, no extra packages)
import test from "node:test";
import assert from "node:assert/strict";
import { FlappyEngine, H, GROUND_H } from "./engine.js";

const STEP = 1 / 60;
const fixedRandom = () => 0.5;

function run(engine, seconds) {
  for (let t = 0; t < seconds; t += STEP) engine.update(STEP);
}

test("bird bobs and does not fall while waiting to start", () => {
  const e = new FlappyEngine(fixedRandom);
  run(e, 3);
  assert.equal(e.state, "ready");
  assert.ok(e.bird.y > 200 && e.bird.y < 330);
});

test("first flap starts the game and moves bird upward", () => {
  const e = new FlappyEngine(fixedRandom);
  e.flap();
  assert.equal(e.state, "playing");
  assert.ok(e.bird.vy < 0);
});

test("gravity pulls the bird down and ground ends the game", () => {
  const e = new FlappyEngine(fixedRandom);
  e.start();
  run(e, 3);
  assert.equal(e.state, "over");
  assert.equal(e.bird.y, H - GROUND_H - 14);
});

test("pipes spawn and move from right to left", () => {
  const e = new FlappyEngine(fixedRandom);
  e.start();
  e.bird.y = 300;
  e.update(STEP);
  assert.equal(e.pipes.length, 1);
  const x0 = e.pipes[0].x;
  e.bird.vy = 0;
  e.update(STEP);
  assert.ok(e.pipes[0].x < x0);
});

test("hitting a pipe ends the game", () => {
  const e = new FlappyEngine(fixedRandom);
  e.start();
  e.pipes.push({ x: e.bird.x - 10, top: 50, passed: false });
  e.bird.y = 400; // far below the gap
  e.bird.vy = 0;
  e.update(STEP);
  assert.equal(e.state, "over");
});

test("flying through the gap scores a point for each pipe passed", () => {
  const e = new FlappyEngine(fixedRandom);
  e.start();
  // Bot: keep the bird near the middle of the next gap.
  let guard = 0;
  while (e.score < 3 && e.state === "playing" && guard++ < 60 * 60) {
    const next = e.pipes.find((p) => p.x + 64 > e.bird.x - 14);
    const target = next ? next.top + 80 : 300;
    if (e.bird.y > target + 10 && e.bird.vy > 0) e.flap();
    e.update(STEP);
  }
  assert.equal(e.state, "playing", "bot should survive");
  assert.equal(e.score, 3);
});

test("flap is ignored after game over and reset restores a fresh game", () => {
  const e = new FlappyEngine(fixedRandom);
  e.start();
  run(e, 3);
  const y = e.bird.y;
  e.flap();
  assert.equal(e.state, "over");
  assert.equal(e.bird.y, y);
  e.reset();
  assert.equal(e.state, "ready");
  assert.equal(e.score, 0);
  assert.equal(e.pipes.length, 0);
});

test("draw runs against a canvas context without throwing", () => {
  const calls = [];
  const ctx = new Proxy(
    {},
    {
      get: (_, prop) => {
        if (prop === "createLinearGradient") return () => ({ addColorStop() {} });
        return (...args) => calls.push([prop, args]);
      },
      set: () => true,
    }
  );
  const e = new FlappyEngine(fixedRandom);
  e.start();
  e.update(STEP);
  e.draw(ctx, 5);
  assert.ok(calls.length > 20);
});
