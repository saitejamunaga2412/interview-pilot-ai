import React, { useCallback, useEffect, useRef, useState } from "react";
import ThreeViewport from "../three/ThreeViewport";
import { Award, BookOpen, CheckCircle2, ClipboardCheck, Code2, FileCheck2 } from "lucide-react";

const COMMAND_STAGES = [
  {
    id: "assess",
    step: "01",
    label: "Assess",
    subtitle: "Baseline Skill Check",
    detail: "Diagnostic quiz & skill baseline without fabricated scores",
    accentCss: "#0F766E",
    icon: ClipboardCheck,
  },
  {
    id: "learn",
    step: "02",
    label: "Learn",
    subtitle: "Structured Concept Modules",
    detail: "Step-by-step SQL, DSA, ML & Core CS interactive workspaces",
    accentCss: "#2563EB",
    icon: BookOpen,
  },
  {
    id: "practise",
    step: "03",
    label: "Practise",
    subtitle: "Sandbox Execution Lab",
    detail: "Judge0 coding arena, SQL sandbox & deterministic trace stepping",
    accentCss: "#C83E21",
    icon: Code2,
  },
  {
    id: "improve",
    step: "04",
    label: "Improve",
    subtitle: "Resume & Mistake Remediation",
    detail: "Evidence-grounded ATS diffs & targeted Mistake Book revision",
    accentCss: "#D97706",
    icon: FileCheck2,
  },
  {
    id: "ready",
    step: "05",
    label: "Placement Ready",
    subtitle: "Interview & Company Readiness",
    detail: "Mock interviews & company tracks calibrated to your progress",
    accentCss: "#059669",
    icon: Award,
  },
];

function drawStageCardTexture(THREE, stage, isDark) {
  const canvas = document.createElement("canvas");
  canvas.width = 360;
  canvas.height = 460;
  const ctx = canvas.getContext("2d");

  const bgTop = isDark ? "#171B24" : "#FFFFFF";
  const bgBot = isDark ? "#10131A" : "#FAF7F2";
  const grad = ctx.createLinearGradient(0, 0, 0, canvas.height);
  grad.addColorStop(0, bgTop);
  grad.addColorStop(1, bgBot);

  // Rounded card backdrop
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  // Top accent ribbon
  ctx.fillStyle = stage.accentCss;
  ctx.fillRect(0, 0, canvas.width, 12);

  // Crisp subtle border
  ctx.strokeStyle = isDark ? "rgba(255,255,255,0.14)" : "rgba(15,23,42,0.12)";
  ctx.lineWidth = 4;
  ctx.strokeRect(2, 2, canvas.width - 4, canvas.height - 4);

  // Header badge & title
  ctx.fillStyle = stage.accentCss;
  ctx.font = "700 22px monospace";
  ctx.fillText(`STAGE ${stage.step}`, 28, 56);

  ctx.fillStyle = isDark ? "#F8FAFC" : "#0E1014";
  ctx.font = "800 32px sans-serif";
  ctx.fillText(stage.label, 28, 98);

  ctx.fillStyle = isDark ? "#94A3B8" : "#475569";
  ctx.font = "500 18px sans-serif";
  ctx.fillText(stage.subtitle, 28, 128);

  // Stage-specific crisp technical UI graphic
  ctx.fillStyle = isDark ? "#0B0E14" : "#F3EFE7";
  ctx.fillRect(28, 156, 304, 210);
  ctx.strokeStyle = isDark ? "rgba(255,255,255,0.08)" : "rgba(15,23,42,0.08)";
  ctx.lineWidth = 2;
  ctx.strokeRect(28, 156, 304, 210);

  if (stage.id === "assess") {
    const heights = [70, 120, 95, 140];
    heights.forEach((h, i) => {
      ctx.fillStyle = i === 3 ? stage.accentCss : isDark ? "#334155" : "#CBD5E1";
      ctx.fillRect(62 + i * 62, 340 - h, 36, h);
    });
  } else if (stage.id === "learn") {
    [0, 1, 2, 3].forEach((r) => {
      ctx.fillStyle = r === 0 ? stage.accentCss : isDark ? "#334155" : "#CBD5E1";
      ctx.fillRect(52, 186 + r * 42, 256 - r * 30, 20);
    });
  } else if (stage.id === "practise") {
    const widths = [180, 220, 140, 200, 160];
    widths.forEach((w, r) => {
      ctx.fillStyle = r === 0 || r === 3 ? stage.accentCss : isDark ? "#475569" : "#94A3B8";
      ctx.fillRect(52 + (r % 2) * 20, 186 + r * 32, w, 14);
    });
  } else if (stage.id === "improve") {
    ctx.fillStyle = isDark ? "#334155" : "#CBD5E1";
    ctx.fillRect(52, 188, 160, 18);
    ctx.fillRect(52, 222, 230, 14);
    ctx.fillRect(52, 248, 200, 14);
    ctx.fillStyle = "#10B981";
    ctx.fillRect(52, 286, 130, 38);
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "700 18px monospace";
    ctx.fillText("ATS VERIFIED", 64, 311);
  } else {
    ctx.strokeStyle = stage.accentCss;
    ctx.lineWidth = 14;
    ctx.beginPath();
    ctx.arc(180, 265, 68, Math.PI * 0.85, Math.PI * 2.05);
    ctx.stroke();
    ctx.fillStyle = isDark ? "#F8FAFC" : "#0E1014";
    ctx.font = "800 30px sans-serif";
    ctx.fillText("READY", 132, 276);
  }

  // Footer status dot
  ctx.fillStyle = stage.accentCss;
  ctx.beginPath();
  ctx.arc(42, 412, 8, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = isDark ? "#CBD5E1" : "#334155";
  ctx.font = "600 17px monospace";
  ctx.fillText("LIVE WORKSPACE SYNC", 62, 418);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function HeroCommandFallback({ activeIdx, onSelect }) {
  const active = COMMAND_STAGES[activeIdx] || COMMAND_STAGES[0];
  return (
    <div
      className="rounded-xl border border-border bg-bg-base/90 bg-visual-grid p-4 space-y-3"
      data-testid="hero-journey-fallback"
    >
      <div className="flex items-center justify-between text-[11px] font-mono text-text-muted">
        <span className="font-bold text-primary-600 dark:text-primary-400">
          PLACEMENT COMMAND ARCHITECTURE
        </span>
        <span>5 Connected Stages</span>
      </div>
      <div className="grid grid-cols-5 gap-1.5">
        {COMMAND_STAGES.map((st, idx) => {
          const Icon = st.icon;
          const isSel = idx === activeIdx;
          return (
            <button
              key={st.id}
              type="button"
              onClick={() => onSelect(idx)}
              className={`p-2 rounded-lg border text-left transition-colors cursor-pointer ${
                isSel
                  ? "bg-primary-600 text-white border-primary-600"
                  : "bg-surface border-border text-text-primary hover:border-primary-500/40"
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-[9px] font-mono opacity-80">{st.step}</span>
                <Icon className="w-3 h-3 shrink-0" />
              </div>
              <div className="text-[10px] font-bold leading-tight truncate">{st.label}</div>
            </button>
          );
        })}
      </div>
      <div className="rounded-lg bg-surface border border-border px-3 py-2 flex items-center gap-2 text-xs">
        <CheckCircle2 className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400 shrink-0" />
        <span className="text-text-secondary">
          <strong className="text-text-primary">{active.label}:</strong> {active.detail}
        </span>
      </div>
    </div>
  );
}

/**
 * Refined Architectural 3D Placement Workstation Carousel:
 * Crisp layered UI glass cards along a smooth ascending CatmullRom spline curve.
 * Eliminates chunky wireframe-grid blocks and astrology/planet spheres cleanly.
 */
export default function LandingJourneyHero3D() {
  const [activeIdx, setActiveIdx] = useState(2);
  const activeRef = useRef(2);

  useEffect(() => {
    activeRef.current = activeIdx;
  }, [activeIdx]);

  const buildScene = useCallback(({ THREE, scene, camera, isDark }) => {
    camera.position.set(0, 0.35, 5.2);
    camera.lookAt(0, 0, 0);

    const ambient = new THREE.AmbientLight(0xffffff, isDark ? 0.9 : 1.05);
    scene.add(ambient);

    const keyLight = new THREE.DirectionalLight(0xfff6ed, 1.15);
    keyLight.position.set(3, 5, 6);
    scene.add(keyLight);

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    // Smooth ascending spline conduit behind floating workspace panels (NO wireframe grid floor)
    const curvePts = [
      new THREE.Vector3(-2.3, -0.35, -0.35),
      new THREE.Vector3(-1.15, -0.15, -0.15),
      new THREE.Vector3(0, 0.05, 0.1),
      new THREE.Vector3(1.15, 0.25, -0.15),
      new THREE.Vector3(2.3, 0.45, -0.35),
    ];
    const spineCurve = new THREE.CatmullRomCurve3(curvePts);
    const tubeGeo = new THREE.TubeGeometry(spineCurve, 48, 0.025, 10, false);
    const tubeMat = new THREE.MeshStandardMaterial({
      color: isDark ? 0xf06a4e : 0xc83e21,
      emissive: isDark ? 0xf06a4e : 0xc83e21,
      emissiveIntensity: 0.3,
      roughness: 0.3,
    });
    rootGroup.add(new THREE.Mesh(tubeGeo, tubeMat));

    const panelGroups = [];
    const hitTargets = [];

    const xOffsets = [-2.25, -1.12, 0, 1.12, 2.25];
    const yOffsets = [-0.28, -0.12, 0.06, 0.18, 0.32];
    const zOffsets = [-0.4, -0.15, 0.22, -0.15, -0.4];

    COMMAND_STAGES.forEach((st, idx) => {
      const cardGroup = new THREE.Group();
      cardGroup.position.set(xOffsets[idx], yOffsets[idx], zOffsets[idx]);
      cardGroup.rotation.y = (2 - idx) * 0.16;

      // Brushed metallic backing bezel
      const bezel = new THREE.Mesh(
        new THREE.BoxGeometry(1.06, 1.36, 0.045),
        new THREE.MeshStandardMaterial({
          color: isDark ? 0x222834 : 0xd6cfc2,
          roughness: 0.35,
          metalness: 0.25,
        })
      );
      bezel.userData = { idx };
      cardGroup.add(bezel);
      hitTargets.push(bezel);

      // Front live UI canvas face
      const uiTex = drawStageCardTexture(THREE, st, isDark);
      const face = new THREE.Mesh(
        new THREE.PlaneGeometry(1.0, 1.3),
        new THREE.MeshBasicMaterial({ map: uiTex })
      );
      face.position.z = 0.026;
      face.userData = { idx };
      cardGroup.add(face);
      hitTargets.push(face);

      cardGroup.userData = { baseY: yOffsets[idx], baseZ: zOffsets[idx], bezel };
      rootGroup.add(cardGroup);
      panelGroups.push(cardGroup);
    });

    const raycaster = new THREE.Raycaster();
    let targetYaw = 0;
    let targetPitch = 0;
    let curYaw = 0;
    let curPitch = 0;

    return {
      onThemeChange(nextDark) {
        ambient.intensity = nextDark ? 0.9 : 1.05;
      },
      onHover(ndcX, ndcY) {
        targetYaw = ndcX * 0.22;
        targetPitch = ndcY * 0.08;
      },
      onDrag(dx, dy) {
        targetYaw = Math.max(-0.55, Math.min(0.55, targetYaw + dx * 0.006));
        targetPitch = Math.max(-0.22, Math.min(0.22, targetPitch + dy * 0.004));
      },
      onClick(ndcX, ndcY, cam) {
        raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), cam);
        const hits = raycaster.intersectObjects(hitTargets, false);
        if (hits.length > 0 && typeof hits[0].object.userData.idx === "number") {
          setActiveIdx(hits[0].object.userData.idx);
        }
      },
      onReset() {
        targetYaw = 0;
        targetPitch = 0;
      },
      onFrame(dt, elapsed) {
        curYaw += (targetYaw + Math.sin(elapsed * 0.45) * 0.04 - curYaw) * Math.min(1, dt * 4);
        curPitch += (targetPitch - curPitch) * Math.min(1, dt * 4);
        rootGroup.rotation.y = curYaw;
        rootGroup.rotation.x = curPitch;

        const sel = activeRef.current;
        panelGroups.forEach((pg, idx) => {
          const isSel = idx === sel;
          const liftY = isSel ? 0.14 + Math.sin(elapsed * 2) * 0.025 : 0;
          const pullZ = isSel ? 0.35 : 0;
          const sc = isSel ? 1.12 : 0.94;
          pg.position.y += (pg.userData.baseY + liftY - pg.position.y) * Math.min(1, dt * 6);
          pg.position.z += (pg.userData.baseZ + pullZ - pg.position.z) * Math.min(1, dt * 6);
          pg.scale.x += (sc - pg.scale.x) * Math.min(1, dt * 6);
          pg.scale.y += (sc - pg.scale.y) * Math.min(1, dt * 6);
        });
      },
    };
  }, []);

  const active = COMMAND_STAGES[activeIdx] || COMMAND_STAGES[0];
  const ActiveIcon = active.icon;

  return (
    <div className="space-y-3" data-testid="landing-hero-3d">
      <ThreeViewport
        buildScene={buildScene}
        minHeight={290}
        disableOnMobile={true}
        ariaLabel="Interactive 3D architectural workspace showing the 5 connected placement preparation stages"
        fallback={<HeroCommandFallback activeIdx={activeIdx} onSelect={setActiveIdx} />}
      />

      <div className="grid grid-cols-5 gap-1.5" role="tablist" aria-label="Placement pipeline stages">
        {COMMAND_STAGES.map((st, idx) => {
          const Icon = st.icon;
          const isSel = idx === activeIdx;
          return (
            <button
              key={st.id}
              type="button"
              role="tab"
              aria-selected={isSel}
              onClick={() => setActiveIdx(idx)}
              className={`px-2 py-2 rounded-xl border text-left transition-all cursor-pointer ${
                isSel
                  ? "bg-primary-600 text-white border-primary-600 shadow-sm"
                  : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-border-strong"
              }`}
            >
              <div className="flex items-center justify-between text-[9px] font-mono opacity-80">
                <span>{st.step}</span>
                <Icon className="w-3 h-3 shrink-0" />
              </div>
              <div className="text-[11px] font-bold truncate mt-0.5">{st.label}</div>
            </button>
          );
        })}
      </div>

      <div className="rounded-xl bg-surface-2 border border-border px-3.5 py-2.5 flex items-center gap-2.5 text-xs">
        <div
          className="w-7 h-7 rounded-lg flex items-center justify-center text-white shrink-0"
          style={{ backgroundColor: active.accentCss }}
        >
          <ActiveIcon className="w-3.5 h-3.5" />
        </div>
        <div className="min-w-0">
          <div className="font-bold text-text-primary truncate">
            Stage {active.step} · {active.label} — {active.subtitle}
          </div>
          <div className="text-[11px] text-text-secondary truncate">{active.detail}</div>
        </div>
      </div>
    </div>
  );
}
