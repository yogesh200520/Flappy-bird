// Flappy Bird game engine: pure logic + canvas drawing, no React inside.
// Logical canvas is 400x600; CSS scales it for any screen size.

export const W = 400;
export const H = 600;
export const GROUND_H = 80;

const BIRD_X = 110;
const BIRD_R = 14;
const GRAVITY = 1500; // px/s^2
const FLAP_V = -430; // px/s
const MAX_FALL = 700;
const PIPE_W = 64;
const PIPE_GAP = 160;
const PIPE_SPEED = 150; // px/s
const PIPE_SPACING = 230; // px between pipe pairs
const PIPE_MIN_TOP = 70;

export class FlappyEngine {
  constructor(random = Math.random) {
    this.random = random;
    this.reset();
  }

  reset() {
    this.state = "ready"; // ready | playing | over
    this.bird = { x: BIRD_X, y: H / 2 - 30, vy: 0 };
    this.pipes = [];
    this.score = 0;
    this.time = 0;
    this.groundOffset = 0;
    this.cloudOffset = 0;
    this.flapTimer = 0;
  }

  start() {
    if (this.state !== "ready") return;
    this.state = "playing";
    this.flap();
  }

  flap() {
    if (this.state === "ready") return this.start();
    if (this.state !== "playing") return;
    this.bird.vy = FLAP_V;
    this.flapTimer = 0.18;
  }

  spawnPipe() {
    const maxTop = H - GROUND_H - PIPE_GAP - PIPE_MIN_TOP;
    const top = PIPE_MIN_TOP + this.random() * (maxTop - PIPE_MIN_TOP);
    this.pipes.push({ x: W + 10, top, passed: false });
  }

  update(dtRaw) {
    const dt = Math.min(Math.max(dtRaw, 0), 1 / 30);
    this.time += dt;
    this.flapTimer = Math.max(0, this.flapTimer - dt);

    if (this.state === "ready") {
      this.bird.y = H / 2 - 30 + Math.sin(this.time * 4) * 8;
      this.groundOffset = (this.groundOffset + PIPE_SPEED * dt) % 24;
      this.cloudOffset = (this.cloudOffset + 12 * dt) % W;
      return;
    }

    const bird = this.bird;
    bird.vy = Math.min(bird.vy + GRAVITY * dt, MAX_FALL);
    bird.y += bird.vy * dt;

    if (this.state === "over") {
      const floor = H - GROUND_H - BIRD_R;
      if (bird.y > floor) {
        bird.y = floor;
        bird.vy = 0;
      }
      return;
    }

    // playing
    this.groundOffset = (this.groundOffset + PIPE_SPEED * dt) % 24;
    this.cloudOffset = (this.cloudOffset + 12 * dt) % W;

    const last = this.pipes[this.pipes.length - 1];
    if (!last || last.x < W - PIPE_SPACING) this.spawnPipe();

    for (const pipe of this.pipes) {
      pipe.x -= PIPE_SPEED * dt;
      if (!pipe.passed && pipe.x + PIPE_W < bird.x - BIRD_R) {
        pipe.passed = true;
        this.score += 1;
      }
    }
    this.pipes = this.pipes.filter((p) => p.x + PIPE_W > -10);

    if (bird.y - BIRD_R < 0) {
      bird.y = BIRD_R; // ceiling just stops the bird
      if (bird.vy < 0) bird.vy = 0;
    }
    if (this.collides()) this.state = "over";
  }

  collides() {
    const { x, y } = this.bird;
    if (y + BIRD_R >= H - GROUND_H) {
      this.bird.y = H - GROUND_H - BIRD_R;
      return true;
    }
    for (const p of this.pipes) {
      if (x + BIRD_R > p.x && x - BIRD_R < p.x + PIPE_W) {
        if (y - BIRD_R < p.top || y + BIRD_R > p.top + PIPE_GAP) return true;
      }
    }
    return false;
  }

  // ---------- drawing ----------
  draw(ctx, highScore = 0) {
    this.drawSky(ctx);
    this.drawClouds(ctx);
    for (const p of this.pipes) this.drawPipe(ctx, p);
    this.drawGround(ctx);
    this.drawBird(ctx);
    this.drawScore(ctx, highScore);
  }

  drawSky(ctx) {
    const g = ctx.createLinearGradient(0, 0, 0, H - GROUND_H);
    g.addColorStop(0, "#4ec0ca");
    g.addColorStop(1, "#b8ecf0");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);
  }

  drawClouds(ctx) {
    ctx.fillStyle = "rgba(255,255,255,0.85)";
    const clouds = [
      [60, 110, 1],
      [250, 70, 0.8],
      [180, 200, 1.2],
    ];
    for (const [cx, cy, s] of clouds) {
      const x = ((cx - this.cloudOffset) % W + W) % W;
      for (const dx of [-W, 0]) {
        ctx.beginPath();
        ctx.arc(x + dx, cy, 22 * s, 0, Math.PI * 2);
        ctx.arc(x + dx + 24 * s, cy + 6 * s, 18 * s, 0, Math.PI * 2);
        ctx.arc(x + dx - 24 * s, cy + 6 * s, 16 * s, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  drawPipe(ctx, p) {
    const bottomY = p.top + PIPE_GAP;
    const bodyH = H - GROUND_H;
    const draw = (y, h, capY) => {
      ctx.fillStyle = "#73bf2e";
      ctx.fillRect(p.x, y, PIPE_W, h);
      ctx.fillStyle = "#8fe03c";
      ctx.fillRect(p.x + 6, y, 10, h);
      ctx.fillStyle = "#73bf2e";
      ctx.fillRect(p.x - 4, capY, PIPE_W + 8, 26);
      ctx.strokeStyle = "#2f5d0f";
      ctx.lineWidth = 3;
      ctx.strokeRect(p.x, y, PIPE_W, h);
      ctx.strokeRect(p.x - 4, capY, PIPE_W + 8, 26);
    };
    draw(0, p.top, p.top - 26);
    draw(bottomY, bodyH - bottomY, bottomY);
  }

  drawGround(ctx) {
    ctx.fillStyle = "#ded895";
    ctx.fillRect(0, H - GROUND_H, W, GROUND_H);
    ctx.fillStyle = "#73bf2e";
    ctx.fillRect(0, H - GROUND_H, W, 16);
    ctx.fillStyle = "#9ce659";
    for (let x = -24; x < W + 24; x += 24) {
      ctx.fillRect(x - this.groundOffset, H - GROUND_H, 12, 16);
    }
    ctx.fillStyle = "#2f5d0f";
    ctx.fillRect(0, H - GROUND_H, W, 3);
  }

  drawBird(ctx) {
    const { x, y, vy } = this.bird;
    const angle = Math.max(-0.45, Math.min(vy / 700, 1.1));
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    // body
    ctx.fillStyle = "#f8d648";
    ctx.beginPath();
    ctx.arc(0, 0, BIRD_R, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#533846";
    ctx.lineWidth = 2.5;
    ctx.stroke();
    // wing (flaps up for a short moment after each tap)
    const wingUp = this.flapTimer > 0 || (this.state === "ready" && Math.sin(this.time * 14) > 0);
    ctx.fillStyle = "#f2a93b";
    ctx.beginPath();
    ctx.ellipse(-4, wingUp ? -3 : 4, 8, 5, wingUp ? -0.5 : 0.4, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // eye
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.arc(6, -5, 5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#000";
    ctx.beginPath();
    ctx.arc(8, -5, 2, 0, Math.PI * 2);
    ctx.fill();
    // beak
    ctx.fillStyle = "#e8552d";
    ctx.beginPath();
    ctx.moveTo(10, 1);
    ctx.lineTo(21, 4);
    ctx.lineTo(10, 9);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  drawScore(ctx, highScore) {
    ctx.textAlign = "center";
    ctx.lineJoin = "round";
    ctx.font = "bold 52px 'Trebuchet MS', Verdana, sans-serif";
    ctx.lineWidth = 7;
    ctx.strokeStyle = "#533846";
    ctx.strokeText(String(this.score), W / 2, 80);
    ctx.fillStyle = "#fff";
    ctx.fillText(String(this.score), W / 2, 80);
    ctx.font = "bold 16px 'Trebuchet MS', Verdana, sans-serif";
    ctx.textAlign = "right";
    ctx.fillStyle = "#533846";
    ctx.fillText(`BEST ${highScore}`, W - 12, H - 30);
  }
}
