import React, { useCallback, useEffect, useRef } from "react";
import ThreeViewport from "../three/ThreeViewport";

/**
 * Lazy-loaded Three.js 3D spatial topology renderer for Binary Trees and Graphs.
 * Reflects the deterministic stepData.visual state without replacing 2D step controls.
 */
export default function DSA3DTopologyView({ visual }) {
  const visRef = useRef(visual);
  useEffect(() => {
    visRef.current = visual;
  }, [visual]);

  const buildScene = useCallback(({ THREE, scene, camera, isDark }) => {
    camera.position.set(0, 0.2, 5.2);
    const ambient = new THREE.AmbientLight(0xffffff, isDark ? 0.78 : 0.92);
    scene.add(ambient);

    const light = new THREE.DirectionalLight(0xfff5ea, 1.3);
    light.position.set(3, 5, 5);
    scene.add(light);

    const group = new THREE.Group();
    scene.add(group);

    const sphereGeo = new THREE.SphereGeometry(0.22, 22, 22);
    const nodeEntries = [];
    const vis = visRef.current || {};

    if (vis.kind === "tree" && Array.isArray(vis.nodes)) {
      const coords = vis.nodes.map((n) => ({
        id: n.id,
        x: ((n.x - 50) / 50) * 2.2,
        y: ((50 - n.y) / 50) * 1.45,
        z: ((n.depth % 2 === 0 ? 1 : -1) * n.depth * 0.28),
        parent: n.parent,
      }));

      coords.forEach((c) => {
        const mat = new THREE.MeshStandardMaterial({
          color: 0x64748b,
          roughness: 0.28,
          metalness: 0.15,
        });
        const mesh = new THREE.Mesh(sphereGeo, mat);
        mesh.position.set(c.x, c.y, c.z);
        mesh.userData = { id: c.id };
        group.add(mesh);
        nodeEntries.push(mesh);

        if (c.parent !== null && coords[c.parent]) {
          const p = coords[c.parent];
          const geo = new THREE.BufferGeometry().setFromPoints([
            new THREE.Vector3(p.x, p.y, p.z),
            new THREE.Vector3(c.x, c.y, c.z),
          ]);
          const lineMat = new THREE.LineBasicMaterial({
            color: isDark ? 0x64748b : 0x94a3b8,
            transparent: true,
            opacity: 0.55,
          });
          group.add(new THREE.Line(geo, lineMat));
        }
      });
    } else if (vis.kind === "graph" && Array.isArray(vis.nodes)) {
      const nList = vis.nodes;
      const posMap = {};
      nList.forEach((id, i) => {
        const a = (i / Math.max(1, nList.length)) * Math.PI * 2;
        posMap[id] = [Math.cos(a) * 1.6, Math.sin(a * 1.5) * 0.65, Math.sin(a) * 1.1];
        const mat = new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.28 });
        const mesh = new THREE.Mesh(sphereGeo, mat);
        mesh.position.set(...posMap[id]);
        mesh.userData = { id };
        group.add(mesh);
        nodeEntries.push(mesh);
      });
      Object.entries(vis.adj || {}).forEach(([u, nbrs]) => {
        (nbrs || []).forEach((v) => {
          if (posMap[u] && posMap[v]) {
            const geo = new THREE.BufferGeometry().setFromPoints([
              new THREE.Vector3(...posMap[u]),
              new THREE.Vector3(...posMap[v]),
            ]);
            group.add(
              new THREE.Line(
                geo,
                new THREE.LineBasicMaterial({ color: isDark ? 0x64748b : 0x94a3b8, transparent: true, opacity: 0.5 })
              )
            );
          }
        });
      });
    }

    let yaw = 0.25;
    let pitch = 0.1;

    return {
      onThemeChange(nextDark) {
        ambient.intensity = nextDark ? 0.78 : 0.92;
      },
      onDrag(dx, dy) {
        yaw += dx * 0.008;
        pitch = Math.max(-0.65, Math.min(0.65, pitch + dy * 0.006));
      },
      onReset() {
        yaw = 0.25;
        pitch = 0.1;
      },
      onFrame(dt, _el, _ptr, paused) {
        if (!paused) yaw += dt * 0.22;
        group.rotation.y = yaw;
        group.rotation.x = pitch;

        const curVis = visRef.current || {};
        nodeEntries.forEach((mesh) => {
          const id = mesh.userData.id;
          let hex = 0x64748b;
          let scale = 1;
          if (curVis.kind === "tree") {
            if (curVis.foundId === id) {
              hex = 0x059669;
              scale = 1.32;
            } else if (curVis.activeId === id) {
              hex = 0xc83e21;
              scale = 1.25;
            } else if ((curVis.visitedIds || []).includes(id)) {
              hex = 0x0f766e;
              scale = 1.08;
            }
          } else if (curVis.kind === "graph") {
            if (curVis.current === id) {
              hex = 0xc83e21;
              scale = 1.28;
            } else if ((curVis.visited || []).includes(id)) {
              hex = 0x059669;
              scale = 1.1;
            } else if ((curVis.queue || []).includes(id)) {
              hex = 0xd97706;
              scale = 1.12;
            }
          }
          mesh.material.color.setHex(hex);
          mesh.material.emissive.setHex(hex);
          mesh.material.emissiveIntensity = scale > 1.15 ? 0.45 : 0.12;
          mesh.scale.setScalar(scale);
        });
      },
    };
  }, [visual?.kind, (visual?.nodes || []).length]);

  return (
    <ThreeViewport
      buildScene={buildScene}
      minHeight={210}
      ariaLabel="Interactive 3D data structure spatial topology"
      dependencies={[visual?.kind, (visual?.nodes || []).length]}
      fallback={
        <div className="p-4 text-center text-xs font-mono text-text-muted">
          WebGL 3D view unavailable — using crisp 2D interactive canvas.
        </div>
      }
    />
  );
}
