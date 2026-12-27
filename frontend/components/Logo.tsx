"use client";

import { useEffect, useRef } from "react";

const EYES = [37, 63];
const EYE_Y = 53;
const REACH = 6; // How far an eye can move, in viewBox units.

/** A sheet of paper with a face. Its eyes follow the cursor, or the last tap. */
export function Logo({ className }: { className?: string }) {
  const svg = useRef<SVGSVGElement>(null);
  const eyes = useRef<(SVGGElement | null)[]>([]);

  useEffect(() => {
    function look(event: PointerEvent) {
      const box = svg.current?.getBoundingClientRect();
      if (!box?.width) return;
      const unit = box.width / 100;
      EYES.forEach((x, i) => {
        const dx = event.clientX - box.left - x * unit;
        const dy = event.clientY - box.top - EYE_Y * unit;
        const distance = Math.hypot(dx, dy) || 1;
        const move = REACH * Math.min(1, distance / (30 * unit));
        const to = `translate(${(dx / distance) * move}px, ${(dy / distance) * move}px)`;
        eyes.current[i]?.style.setProperty("transform", to);
      });
    }
    function rest(event: PointerEvent) {
      if (event.pointerType !== "mouse") return;
      eyes.current.forEach((eye) => eye?.style.removeProperty("transform"));
    }
    const page = document.documentElement;
    window.addEventListener("pointermove", look);
    window.addEventListener("pointerdown", look);
    page.addEventListener("pointerleave", rest);
    return () => {
      window.removeEventListener("pointermove", look);
      window.removeEventListener("pointerdown", look);
      page.removeEventListener("pointerleave", rest);
    };
  }, []);

  return (
    <svg ref={svg} viewBox="0 0 100 100" aria-hidden="true" className={className}>
      <g fill="#fff" stroke="#000" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M24 5H60L85 30V86a9 9 0 0 1-9 9H24a9 9 0 0 1-9-9V14a9 9 0 0 1 9-9Z" />
        <path d="M60 5V22a8 8 0 0 0 8 8H85Z" />
        <path d="M43 70q7 6.5 14 0" />
      </g>
      {EYES.map((x, i) => (
        <g
          key={x}
          ref={(eye) => {
            eyes.current[i] = eye;
          }}
          className="transition-transform duration-100 ease-out motion-reduce:transition-none"
        >
          <ellipse className="logo-blink" cx={x} cy={EYE_Y} rx="5.5" ry="7.5" />
        </g>
      ))}
    </svg>
  );
}
