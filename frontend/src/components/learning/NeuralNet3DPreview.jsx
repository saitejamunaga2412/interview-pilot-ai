import React, { useCallback, useEffect, useRef } from "react";
import ThreeViewport from "../three/ThreeViewport";

/**
 * Lazy-loaded Three.js 3D Neural Network Forward & Backpropagation Visualizer.
 * Clearly shows Input -> Hidden ReLU -> Output layers in 3D space.
 */
export default function NeuralNet3DPreview({ activeStage = 2 }) {
  const stageRef = useRef(activeStage);
  useEffect(() => {
    stageRef.current = activeStage;
  }, [activeStage]);

  const buildScene = useCallback(({ THREE, scene, camera, isDark }) => {
    camera.position.set(0, 0.25, 5.4);
    const ambient = new THREE.AmbientLight(0xffffff, isDark ? 0.8 : 0.92);
    scene.add(ambient);

    const dir = new THREE.DirectionalLight(0xfff5ea, 1.3);
    dir.position.set(3, 4, 5);
    scene.add(dir);

    const group = new THREE.Group();
    scene.add(group);

    const layers = [
      { layerIdx: 0, x: -1.7, ys: [0.65, -0.65], hex: 0x0f766e },
      { layerIdx: 1, x: 0, ys: [1.05, 0, -1.05], hex: 0xc83e21 },
      { layerIdx: 2, x: 1.7, ys: [0], hex: 0x059669 },
    ];

    const sphereGeo = new THREE.SphereGeometry(0.22, 22, 22);
    const layerMeshes = [];
    const layerPos = [[], [], []];

    layers.forEach((lay, li) => {
      lay.ys.forEach((y, ni) => {
        const z = (ni % 2 === 0 ? 1 : -1) * 0.25;
        const mat = new THREE.MeshStandardMaterial({
          color: lay.hex,
          roughness: 0.25,
          metalness: 0.18,
          emissive: lay.hex,
        });
        const m = new THREE.Mesh(sphereGeo, mat);
        m.position.set(lay.x, y, z);
        m.userData = { layerIdx: li };
        group.add(m);
        layerMeshes.push(m);
        layerPos[li].push(new THREE.Vector3(lay.x, y, z));
      });
    });

    const edges = [];
    for (let li = 0; li < 2; li++) {
      layerPos[li].forEach((fromV) => {
        layerPos[li + 1].forEach((toV) => {
          const geo = new THREE.BufferGeometry().setFromPoints([fromV, toV]);
          const mat = new THREE.LineBasicMaterial({
            color: isDark ? 0xf06a4e : 0xc83e21,
            transparent: true,
            opacity: 0.45,
          });
          const ln = new THREE.Line(geo, mat);
          ln.userData = { fromLayer: li };
          group.add(ln);
          edges.push(ln);
        });
      });
    }

    let yaw = 0.28;
    let pitch = 0.12;

    return {
      onThemeChange(nextDark) {
        ambient.intensity = nextDark ? 0.8 : 0.92;
      },
      onDrag(dx, dy) {
        yaw += dx * 0.008;
        pitch = Math.max(-0.6, Math.min(0.6, pitch + dy * 0.006));
      },
      onReset() {
        yaw = 0.28;
        pitch = 0.12;
      },
      onFrame(dt, _el, _ptr, paused) {
        if (!paused) yaw += dt * 0.2;
        group.rotation.y = yaw;
        group.rotation.x = pitch;

        const st = stageRef.current ?? 0;
        const activeLayer = st <= 1 ? 0 : st <= 3 ? 1 : 2;
        const isBackprop = st >= 4;

        layerMeshes.forEach((m) => {
          const isAct = m.userData.layerIdx === activeLayer || isBackprop;
          m.material.emissiveIntensity = isAct ? 0.5 : 0.14;
          m.scale.setScalar(m.userData.layerIdx === activeLayer ? 1.24 : 1);
        });
        edges.forEach((ln) => {
          ln.material.color.setHex(isBackprop ? 0xd97706 : 0xc83e21);
          ln.material.opacity = isBackprop || ln.userData.fromLayer <= activeLayer ? 0.78 : 0.25;
        });
      },
    };
  }, []);

  return (
    <ThreeViewport
      buildScene={buildScene}
      minHeight={200}
      ariaLabel="Interactive 3D Multi-Layer Neural Network Architecture"
      fallback={
        <div className="p-4 text-center text-xs font-mono text-text-muted">
          WebGL unavailable — 2D Neural Network layer diagram remains active.
        </div>
      }
    />
  );
}
