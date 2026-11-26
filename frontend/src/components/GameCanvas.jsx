import React, { useCallback, useEffect, useRef, useState } from "react";
import { FlappyEngine, W, H } from "../game/engine.js";

export default function GameCanvas({ highScore, onGameOver }) {
  const canvasRef = useRef(null);
  const engineRef = useRef(null);
  const reportedRef = useRef(false);
  const highScoreRef = useRef(highScore);
  const onGameOverRef = useRef(onGameOver);
  const [status, setStatus] = useState("ready"); // ready | playing | over
  const [finalScore, setFinalScore] = useState(0);

  highScoreRef.current = highScore;
  onGameOverRef.current = onGameOver;

  if (!engineRef.current) engineRef.current = new FlappyEngine();

  const begin = useCallback(() => {
    const engine = engineRef.current;
    if (engine.state === "over") engine.reset();
    reportedRef.current = false;
    engine.start();
    setStatus("playing");
  }, []);

  const flap = useCallback(() => {
    const engine = engineRef.current;
    if (engine.state === "playing") engine.flap();
    else if (engine.state === "ready") begin();
  }, [begin]);

  // Render loop
  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    ctx.scale(dpr, dpr);

    let raf;
    let last = performance.now();
    const loop = (now) => {
      const engine = engineRef.current;
      engine.update((now - last) / 1000);
      last = now;
      engine.draw(ctx, highScoreRef.current);
      if (engine.state === "over" && !reportedRef.current) {
        reportedRef.current = true;
        setFinalScore(engine.score);
        setStatus("over");
        onGameOverRef.current(engine.score);
      }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  // Keyboard: SPACE (or arrow up) flaps, unless the user is typing in a form field.
  useEffect(() => {
    const onKey = (e) => {
      if (e.code !== "Space" && e.code !== "ArrowUp") return;
      const tag = (e.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "button") return;
      e.preventDefault();
      if (!e.repeat) flap();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [flap]);

  const onPointerDown = (e) => {
    e.preventDefault();
    flap();
  };

  return (
    <div className="game-wrap">
      <canvas
        ref={canvasRef}
        className="game-canvas"
        aria-label="Flappy Bird game. Press space, click or tap to flap."
        onPointerDown={onPointerDown}
      />
      {status === "ready" && (
        <div className="overlay">
          <h2 className="logo">Flappy Bird</h2>
          <p>Press SPACE, click or tap to fly</p>
          <button className="btn btn-play" onClick={begin}>
            ▶ Play
          </button>
        </div>
      )}
      {status === "over" && (
        <div className="overlay">
          <h2 className="logo over">Game Over</h2>
          <div className="scorecard">
            <div>
              <span>Score</span>
              <strong>{finalScore}</strong>
            </div>
            <div>
              <span>Best</span>
              <strong>{Math.max(highScore, finalScore)}</strong>
            </div>
          </div>
          <button className="btn btn-play" onClick={begin}>
            ↻ Restart
          </button>
        </div>
      )}
    </div>
  );
}
