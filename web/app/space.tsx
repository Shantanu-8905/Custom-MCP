"use client";

import { useEffect, useRef } from "react";

type Dot = { x: number; y: number; z: number };

const COUNT = 240;
const LINK_DISTANCE = 120;
const CALM_SPEED = 0.035;
const THINKING_SPEED = 0.3;

function placeDot(dot: Dot, z: number) {
  dot.x = (Math.random() * 2 - 1) * 1.25;
  dot.y = (Math.random() * 2 - 1) * 1.25;
  dot.z = z;
}

export function Space({ thinking, moving }: { thinking: boolean; moving: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const thinkingRef = useRef(thinking);

  useEffect(() => {
    thinkingRef.current = thinking;
  }, [thinking]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return;

    const dots = Array.from({ length: COUNT }, () => {
      const dot = { x: 0, y: 0, z: 1 };
      placeDot(dot, 0.3 + Math.random() * 0.7);
      return dot;
    });
    const still = !moving || matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = 0;
    let height = 0;
    let speed = CALM_SPEED;
    let last = performance.now();
    let frame = 0;
    const pointer = { x: 0, y: 0 };
    const view = { x: 0, y: 0 };

    function draw() {
      if (!canvas || !context) return;
      context.clearRect(0, 0, width, height);
      const color = getComputedStyle(canvas).color;
      context.fillStyle = color;
      context.strokeStyle = color;
      const energy = (speed - CALM_SPEED) / (THINKING_SPEED - CALM_SPEED);

      const points = [];
      for (const dot of dots) {
        const x = width / 2 + (dot.x / dot.z) * width * 0.4 - (view.x * 26) / dot.z;
        const y = height / 2 + (dot.y / dot.z) * height * 0.4 - (view.y * 26) / dot.z;
        if (x < 0 || x > width || y < 0 || y > height) {
          placeDot(dot, 0.7 + Math.random() * 0.3);
          continue;
        }
        const near = 1 - dot.z;
        points.push({ x, y, near });
        context.globalAlpha = Math.min(1, near * 1.8) * (0.8 + energy * 0.2);
        context.beginPath();
        context.arc(x, y, 0.8 + near * near * 3.2, 0, Math.PI * 2);
        context.fill();
      }

      context.lineWidth = 0.7;
      for (let i = 0; i < points.length; i++) {
        for (let j = i + 1; j < points.length; j++) {
          const distance = Math.hypot(points[i].x - points[j].x, points[i].y - points[j].y);
          if (distance > LINK_DISTANCE) continue;
          const near = Math.min(points[i].near, points[j].near);
          context.globalAlpha = (1 - distance / LINK_DISTANCE) * near * (0.5 + energy * 0.5);
          context.beginPath();
          context.moveTo(points[i].x, points[i].y);
          context.lineTo(points[j].x, points[j].y);
          context.stroke();
        }
      }
    }

    function tick(now: number) {
      const seconds = Math.min((now - last) / 1000, 0.05);
      last = now;
      const target = thinkingRef.current ? THINKING_SPEED : CALM_SPEED;
      speed += (target - speed) * Math.min(1, seconds * 2.5);
      view.x += (pointer.x - view.x) * Math.min(1, seconds * 3);
      view.y += (pointer.y - view.y) * Math.min(1, seconds * 3);
      for (const dot of dots) {
        dot.z -= speed * seconds;
        if (dot.z < 0.08) placeDot(dot, 1);
      }
      draw();
      frame = requestAnimationFrame(tick);
    }

    function resize() {
      if (!canvas || !context) return;
      const ratio = Math.min(devicePixelRatio, 2);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      draw();
    }

    function follow(event: PointerEvent) {
      pointer.x = event.clientX / innerWidth - 0.5;
      pointer.y = event.clientY / innerHeight - 0.5;
    }

    const colorChanges = new MutationObserver(draw);
    colorChanges.observe(document.documentElement, { attributes: true });
    addEventListener("resize", resize);
    resize();
    if (!still) {
      addEventListener("pointermove", follow);
      frame = requestAnimationFrame(tick);
    }

    return () => {
      cancelAnimationFrame(frame);
      colorChanges.disconnect();
      removeEventListener("resize", resize);
      removeEventListener("pointermove", follow);
    };
  }, [moving]);

  return <canvas ref={canvasRef} aria-hidden className="pointer-events-none fixed inset-0 -z-10 size-full text-dot" />;
}
