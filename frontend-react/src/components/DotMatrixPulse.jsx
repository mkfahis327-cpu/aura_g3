import { useEffect, useRef } from "react";

/**
 * Radial dot-matrix pulse visualizer modeled on the reference video animation.
 * Renders a crisp matrix of dots where a luminous circular wavefront expands
 * outward from the origin and smoothly recedes back to a calm resting grid.
 */
function DotMatrixPulse({
  cols = 11,
  rows = 15,
  gap = 20,
  baseRadius = 1.7,
  maxRadius = 6.2,
  speed = 1.0,
  ringWidth = 0.22,
  mode = "idle", // "idle" | "thinking" | "streaming" | "burst"
  interactive = true,
  className = "",
}) {
  const canvasRef = useRef(null);
  const ripplesRef = useRef([]);
  const dimsRef = useRef({ width: 0, height: 0 });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    const padding = maxRadius + 6;
    const width = (cols - 1) * gap + padding * 2;
    const height = (rows - 1) * gap + padding * 2;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    dimsRef.current = { width, height };

    canvas.width = Math.max(1, Math.round(width * dpr));
    canvas.height = Math.max(1, Math.round(height * dpr));
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;

    const centerX = width / 2;
    const centerY = height / 2;
    const maxDist = Math.hypot(centerX - padding, centerY - padding) || 1;
    const totalDots = cols * rows;
    const useShadowBlur = totalDots <= 400;

    const modeConfig = {
      idle: { cycleMs: 2100, activeRatio: 0.78, minAlpha: 0.26, maxAlpha: 0.96, doubleWave: false },
      thinking: { cycleMs: 1450, activeRatio: 0.88, minAlpha: 0.32, maxAlpha: 1.0, doubleWave: false },
      streaming: { cycleMs: 1200, activeRatio: 0.92, minAlpha: 0.3, maxAlpha: 1.0, doubleWave: true },
      burst: { cycleMs: 950, activeRatio: 0.9, minAlpha: 0.34, maxAlpha: 1.0, doubleWave: true },
    };

    let rafId = 0;
    const startTime = performance.now();

    function computeWaveIntensity(normDist, wavePhase, sigma) {
      const eased = 1 - Math.pow(1 - wavePhase, 1.28);
      const radius = eased * (1.16 + sigma * 1.4);
      const diff = normDist - radius;
      const gauss = Math.exp(-(diff * diff) / (2 * sigma * sigma));

      const entry = Math.min(1, wavePhase * 6.5);
      const exit = wavePhase > 0.72 ? Math.max(0, 1 - (wavePhase - 0.72) / 0.28) : 1;
      return gauss * entry * exit;
    }

    function render(now) {
      const cfg = modeConfig[mode] || modeConfig.idle;
      const effectiveCycle = cfg.cycleMs / Math.max(0.25, speed);
      const elapsed = now - startTime;
      const cycleProgress = (elapsed % effectiveCycle) / effectiveCycle;

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      ripplesRef.current = ripplesRef.current.filter(
        (ripple) => now - ripple.createdAt < 1300
      );

      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const x = padding + c * gap;
          const y = padding + r * gap;
          const normDist = Math.hypot(x - centerX, y - centerY) / maxDist;

          let intensity = 0;

          if (cycleProgress < cfg.activeRatio) {
            const wavePhase = cycleProgress / cfg.activeRatio;
            intensity = computeWaveIntensity(normDist, wavePhase, ringWidth);

            if (cfg.doubleWave && wavePhase > 0.32) {
              const secondPhase = (wavePhase - 0.32) / 0.68;
              const secondIntensity =
                computeWaveIntensity(normDist, secondPhase, ringWidth * 0.9) * 0.75;
              intensity = Math.max(intensity, secondIntensity);
            }
          }

          for (const ripple of ripplesRef.current) {
            const rp = (now - ripple.createdAt) / 1300;
            const clickNormDist =
              Math.hypot(x - ripple.x, y - ripple.y) / (maxDist * 1.35);
            const clickIntensity = computeWaveIntensity(
              clickNormDist,
              rp,
              ringWidth * 0.95
            );
            intensity = Math.max(intensity, clickIntensity);
          }

          intensity = Math.min(1, Math.max(0, intensity));

          const radius = baseRadius + (maxRadius - baseRadius) * intensity;
          const alpha = cfg.minAlpha + (cfg.maxAlpha - cfg.minAlpha) * intensity;
          const ch = Math.round(92 + (255 - 92) * intensity);

          if (useShadowBlur && intensity > 0.35) {
            ctx.shadowColor = `rgba(255, 255, 255, ${(intensity * 0.45).toFixed(2)})`;
            ctx.shadowBlur = 10 * intensity;
          } else {
            ctx.shadowBlur = 0;
          }

          ctx.beginPath();
          ctx.arc(x, y, radius, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${ch}, ${ch}, ${Math.min(255, ch + 4)}, ${alpha.toFixed(3)})`;
          ctx.fill();
        }
      }

      rafId = requestAnimationFrame(render);
    }

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [cols, rows, gap, baseRadius, maxRadius, speed, ringWidth, mode]);

  function handlePointerDown(event) {
    if (!interactive) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const { width, height } = dimsRef.current;
    const scaleX = rect.width ? width / rect.width : 1;
    const scaleY = rect.height ? height / rect.height : 1;
    ripplesRef.current.push({
      x: (event.clientX - rect.left) * scaleX,
      y: (event.clientY - rect.top) * scaleY,
      createdAt: performance.now(),
    });
  }

  return (
    <canvas
      ref={canvasRef}
      onPointerDown={handlePointerDown}
      title={interactive ? "Click anywhere on the matrix to emit a pulse" : undefined}
      className={`dot-matrix-canvas ${interactive ? "is-interactive" : ""} ${className}`}
    />
  );
}

export default DotMatrixPulse;
