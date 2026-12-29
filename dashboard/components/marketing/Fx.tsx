"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";

/**
 * All the page-wide motion on the public pages, driven by plain attributes in the markup:
 *
 *   data-reveal   fades and rises into place the first time it is scrolled into view
 *   data-count    counts up from zero to the number it contains
 *   data-scrub    gets --p (0 to 1) as it travels up the screen
 *   data-spot     gets the pointer position (--sx/--sy in px, --mx/--my from -1 to 1)
 *   data-tilt     leans towards the pointer (--rx/--ry)
 *
 * Without this script, or when the visitor asks for reduced motion, the page is simply
 * shown in its finished state.
 */
export function Fx() {
  const path = usePathname();

  useEffect(() => {
    const root = document.querySelector<HTMLElement>(".mk");
    if (!root || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    root.classList.add("fx");
    const stop: (() => void)[] = [];

    const countUp = (el: HTMLElement) => {
      const target = Number(el.dataset.count);
      if (!Number.isFinite(target)) return;
      const began = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, (now - began) / 1400);
        el.textContent = String(Math.round(target * (1 - Math.pow(1 - t, 4))));
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };

    const seen = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const el = entry.target as HTMLElement;
          el.setAttribute("data-in", "");
          if (el.dataset.count !== undefined) countUp(el);
          seen.unobserve(el);
        }
      },
      { threshold: 0.12, rootMargin: "0px 0px -6% 0px" },
    );
    root
      .querySelectorAll("[data-reveal],[data-count]")
      .forEach((el) => seen.observe(el));
    stop.push(() => seen.disconnect());

    const scrubbed = [...root.querySelectorAll<HTMLElement>("[data-scrub]")];
    let queued = false;
    const scrub = () => {
      queued = false;
      const height = window.innerHeight;
      for (const el of scrubbed) {
        const top = el.getBoundingClientRect().top;
        const p = Math.max(0, Math.min(1, (height - top) / (height * 0.8)));
        el.style.setProperty("--p", p.toFixed(3));
      }
    };
    const onScroll = () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(scrub);
    };
    if (scrubbed.length) {
      scrub();
      window.addEventListener("scroll", onScroll, { passive: true });
      window.addEventListener("resize", onScroll);
      stop.push(() => {
        window.removeEventListener("scroll", onScroll);
        window.removeEventListener("resize", onScroll);
      });
    }

    for (const el of root.querySelectorAll<HTMLElement>("[data-spot]")) {
      const move = (event: PointerEvent) => {
        const box = el.getBoundingClientRect();
        const x = event.clientX - box.left;
        const y = event.clientY - box.top;
        el.style.setProperty("--sx", `${x}px`);
        el.style.setProperty("--sy", `${y}px`);
        el.style.setProperty("--mx", ((x / box.width) * 2 - 1).toFixed(3));
        el.style.setProperty("--my", ((y / box.height) * 2 - 1).toFixed(3));
      };
      el.addEventListener("pointermove", move);
      stop.push(() => el.removeEventListener("pointermove", move));
    }

    for (const el of root.querySelectorAll<HTMLElement>("[data-tilt]")) {
      const move = (event: PointerEvent) => {
        if (event.pointerType === "touch") return;
        const box = el.getBoundingClientRect();
        const x = (event.clientX - box.left) / box.width - 0.5;
        const y = (event.clientY - box.top) / box.height - 0.5;
        el.style.setProperty("--rx", `${(-y * 9).toFixed(2)}deg`);
        el.style.setProperty("--ry", `${(x * 9).toFixed(2)}deg`);
      };
      const leave = () => {
        el.style.setProperty("--rx", "0deg");
        el.style.setProperty("--ry", "0deg");
      };
      el.addEventListener("pointermove", move);
      el.addEventListener("pointerleave", leave);
      stop.push(() => {
        el.removeEventListener("pointermove", move);
        el.removeEventListener("pointerleave", leave);
      });
    }

    return () => stop.forEach((fn) => fn());
  }, [path]);

  return null;
}
