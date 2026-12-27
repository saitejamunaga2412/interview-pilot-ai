import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { Eye, Pause, Play, RotateCcw } from "lucide-react";

/**
 * Checks whether the browser can initialize a WebGL context cleanly without throwing.
 */
export function hasWebGLSupport() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") ||
          canvas.getContext("webgl") ||
          canvas.getContext("experimental-webgl"))
    );
  } catch {
    return false;
  }
}

/**
 * Reusable, performance-safe Three.js viewport for lazy-loaded 3D components.
 * - Pauses RAF automatically when off-screen via IntersectionObserver.
 * - Clamps devicePixelRatio <= 1.75 for ordinary laptops.
 * - Falls back automatically to accessible static JSX if WebGL fails, context drops,
 *   prefers-reduced-motion is enabled, or on narrow mobile when requested.
 */
export default function ThreeViewport({
  buildScene,
  fallback = null,
  className = "",
  minHeight = 280,
  ariaLabel = "Interactive 3D visualization",
  disableOnMobile = false,
  allowPause = true,
  staticOverride = false,
  onToggleStatic = null,
  dependencies = [],
}) {
  const hostRef = useRef(null);
  const canvasRef = useRef(null);
  const rafRef = useRef(null);
  const isVisibleRef = useRef(true);
  const pausedRef = useRef(false);
  const sceneControllerRef = useRef(null);

  const [paused, setPaused] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [narrowScreen, setNarrowScreen] = useState(false);
  const [webglAvailable, setWebglAvailable] = useState(true);
  const [contextFailed, setContextFailed] = useState(false);
  const [userStatic, setUserStatic] = useState(false);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  useEffect(() => {
    const mqMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    const mqMobile = window.matchMedia?.("(max-width: 639px)");
    const syncMedia = () => {
      setReducedMotion(Boolean(mqMotion?.matches));
      setNarrowScreen(Boolean(mqMobile?.matches));
    };
    syncMedia();
    setWebglAvailable(hasWebGLSupport());

    mqMotion?.addEventListener?.("change", syncMedia);
    mqMobile?.addEventListener?.("change", syncMedia);
    return () => {
      mqMotion?.removeEventListener?.("change", syncMedia);
      mqMobile?.removeEventListener?.("change", syncMedia);
    };
  }, []);

  useEffect(() => {
    const el = hostRef.current;
    if (!el || typeof IntersectionObserver === "undefined") return undefined;
    const obs = new IntersectionObserver(
      (entries) => {
        isVisibleRef.current = Boolean(entries[0]?.isIntersecting);
      },
      { threshold: 0.08 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const showFallback =
    staticOverride ||
    userStatic ||
    reducedMotion ||
    !webglAvailable ||
    contextFailed ||
    (disableOnMobile && narrowScreen);

  useEffect(() => {
    if (showFallback || typeof buildScene !== "function") return undefined;
    const host = hostRef.current;
    const canvas = canvasRef.current;
    if (!host || !canvas) return undefined;

    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas,
        alpha: true,
        antialias: true,
        powerPreference: "low-power",
      });
    } catch {
      setContextFailed(true);
      return undefined;
    }

    const handleContextLost = (e) => {
      e.preventDefault();
      setContextFailed(true);
    };
    canvas.addEventListener("webglcontextlost", handleContextLost, false);

    const rect = host.getBoundingClientRect();
    const width = Math.max(240, Math.round(rect.width || 480));
    const height = Math.max(minHeight, Math.round(rect.height || minHeight));
    const dpr = Math.min(window.devicePixelRatio || 1, 1.75);

    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height, false);
    renderer.outputColorSpace = THREE.SRGBColorSpace;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(44, width / height, 0.1, 100);
    camera.position.set(0, 0.25, 6.2);

    const isDark = document.documentElement.classList.contains("dark");
    const controller = buildScene({
      THREE,
      scene,
      camera,
      renderer,
      isDark,
      width,
      height,
    });
    sceneControllerRef.current = controller;

    // ResizeObserver for crisp responsive scaling
    let resizeObs = null;
    if (typeof ResizeObserver !== "undefined") {
      resizeObs = new ResizeObserver((entries) => {
        const entry = entries[0];
        if (!entry) return;
        const w = Math.max(240, Math.round(entry.contentRect.width));
        const h = Math.max(minHeight, Math.round(entry.contentRect.height));
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h, false);
      });
      resizeObs.observe(host);
    }

    // Theme observer so materials/lights adapt cleanly on Light <-> Dark toggle
    let themeObs = null;
    if (typeof MutationObserver !== "undefined" && controller?.onThemeChange) {
      themeObs = new MutationObserver(() => {
        controller.onThemeChange(document.documentElement.classList.contains("dark"));
      });
      themeObs.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["class"],
      });
    }

    // Pointer state (hover parallax + drag + click)
    const pointer = { x: 0, y: 0, dragging: false, dragMoved: false, lastX: 0, lastY: 0 };
    const toNdc = (clientX, clientY) => {
      const r = canvas.getBoundingClientRect();
      return {
        x: ((clientX - r.left) / Math.max(1, r.width)) * 2 - 1,
        y: -((clientY - r.top) / Math.max(1, r.height)) * 2 + 1,
      };
    };

    const onPointerDown = (e) => {
      pointer.dragging = true;
      pointer.dragMoved = false;
      pointer.lastX = e.clientX;
      pointer.lastY = e.clientY;
    };
    const onPointerMove = (e) => {
      const ndc = toNdc(e.clientX, e.clientY);
      pointer.x = ndc.x;
      pointer.y = ndc.y;
      if (pointer.dragging) {
        const dx = e.clientX - pointer.lastX;
        const dy = e.clientY - pointer.lastY;
        if (Math.abs(dx) > 2 || Math.abs(dy) > 2) pointer.dragMoved = true;
        pointer.lastX = e.clientX;
        pointer.lastY = e.clientY;
        controller?.onDrag?.(dx, dy);
      } else {
        controller?.onHover?.(ndc.x, ndc.y, camera);
      }
    };
    const onPointerUp = (e) => {
      if (pointer.dragging && !pointer.dragMoved) {
        const ndc = toNdc(e.clientX, e.clientY);
        controller?.onClick?.(ndc.x, ndc.y, camera);
      }
      pointer.dragging = false;
    };

    canvas.addEventListener("pointerdown", onPointerDown);
    canvas.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);

    let lastTime = performance.now();
    let elapsed = 0;
    let disposed = false;

    const animate = (now) => {
      if (disposed) return;
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      if (isVisibleRef.current) {
        if (!pausedRef.current && !pointer.dragging) {
          elapsed += dt;
        }
        controller?.onFrame?.(dt, elapsed, pointer, pausedRef.current || pointer.dragging);
        renderer.render(scene, camera);
      }
      rafRef.current = requestAnimationFrame(animate);
    };
    rafRef.current = requestAnimationFrame(animate);

    return () => {
      disposed = true;
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      resizeObs?.disconnect();
      themeObs?.disconnect();
      canvas.removeEventListener("webglcontextlost", handleContextLost);
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      controller?.dispose?.();
      scene.traverse((obj) => {
        if (obj.geometry) obj.geometry.dispose?.();
        if (obj.material) {
          if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose?.());
          else obj.material.dispose?.();
        }
      });
      renderer.dispose();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showFallback, minHeight, ...dependencies]);

  const handleReset = () => {
    sceneControllerRef.current?.onReset?.();
  };

  if (showFallback) {
    return (
      <div
        ref={hostRef}
        className={`relative rounded-2xl ${className}`}
        data-testid="three-fallback-view"
      >
        {onToggleStatic && !reducedMotion && webglAvailable && !contextFailed && (
          <div className="flex justify-end mb-2">
            <button
              type="button"
              onClick={() => {
                setUserStatic(false);
                onToggleStatic(false);
              }}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-border bg-surface text-xs font-medium text-text-secondary hover:text-text-primary cursor-pointer"
            >
              <Eye className="w-3.5 h-3.5 text-primary-500" />
              <span>Enable 3D View</span>
            </button>
          </div>
        )}
        {fallback}
      </div>
    );
  }

  return (
    <div
      ref={hostRef}
      style={{ minHeight }}
      className={`relative overflow-hidden ${className}`}
      data-testid="three-webgl-viewport"
    >
      <canvas
        ref={canvasRef}
        role="img"
        aria-label={ariaLabel}
        className="w-full h-full block cursor-grab active:cursor-grabbing touch-pan-y"
        style={{ minHeight }}
      />
      {(allowPause || onToggleStatic) && (
        <div className="absolute top-3 right-3 z-10 flex items-center gap-1.5">
          {allowPause && (
            <button
              type="button"
              onClick={() => setPaused((p) => !p)}
              aria-label={paused ? "Resume 3D motion" : "Pause 3D motion"}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-border bg-surface/90 backdrop-blur-sm text-[11px] font-medium text-text-secondary hover:text-text-primary shadow-xs cursor-pointer"
            >
              {paused ? <Play className="w-3 h-3" /> : <Pause className="w-3 h-3" />}
              <span>{paused ? "Resume" : "Pause"}</span>
            </button>
          )}
          <button
            type="button"
            onClick={handleReset}
            aria-label="Reset 3D camera"
            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg border border-border bg-surface/90 backdrop-blur-sm text-[11px] font-medium text-text-secondary hover:text-text-primary shadow-xs cursor-pointer"
          >
            <RotateCcw className="w-3 h-3" />
          </button>
          <button
            type="button"
            onClick={() => {
              setUserStatic(true);
              onToggleStatic?.(true);
            }}
            aria-label="Switch to accessible static view"
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-border bg-surface/90 backdrop-blur-sm text-[11px] font-medium text-text-secondary hover:text-text-primary shadow-xs cursor-pointer"
          >
            <Eye className="w-3 h-3" />
            <span>Static</span>
          </button>
        </div>
      )}
    </div>
  );
}
