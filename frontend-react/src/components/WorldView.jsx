import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { Box, CircleHelp, Maximize2, RotateCcw } from "lucide-react";
import "./WorldView.css";

export default function WorldView({ backendOnline }) {
  const mountRef = useRef(null);
  const [objects, setObjects] = useState(5);
  const [view, setView] = useState("orbit");

  useEffect(() => {
    const host = mountRef.current;
    if (!host) return undefined;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#080b12");
    scene.fog = new THREE.Fog("#080b12", 18, 42);
    const camera = new THREE.PerspectiveCamera(50, host.clientWidth / host.clientHeight, 0.1, 100);
    camera.position.set(9, 8, 11);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(host.clientWidth, host.clientHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    host.appendChild(renderer.domElement);

    scene.add(new THREE.HemisphereLight(0xa9c9ff, 0x20202c, 2));
    const sun = new THREE.DirectionalLight(0xffffff, 3);
    sun.position.set(7, 12, 5);
    sun.castShadow = true;
    scene.add(sun);

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(30, 30),
      new THREE.MeshStandardMaterial({ color: "#141c29", roughness: 0.92 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);
    const grid = new THREE.GridHelper(30, 30, "#49617b", "#263448");
    grid.position.y = 0.012;
    scene.add(grid);
    const axes = new THREE.AxesHelper(2.2);
    axes.position.set(-13.5, 0.03, -13.5);
    scene.add(axes);

    const group = new THREE.Group();
    const palette = ["#65d6ff", "#a78bfa", "#54e0b5", "#f6bd60", "#ff7c9c"];
    for (let i = 0; i < 5; i += 1) {
      const geometry = i === 0
        ? new THREE.BoxGeometry(1.5, 1.5, 1.5)
        : i === 1
          ? new THREE.SphereGeometry(0.8, 32, 24)
          : i === 2
            ? new THREE.ConeGeometry(0.75, 1.7, 32)
            : new THREE.BoxGeometry(1.1, 1.1, 1.1);
      const material = new THREE.MeshStandardMaterial({
        color: palette[i], metalness: 0.22, roughness: 0.38,
        emissive: palette[i], emissiveIntensity: 0.08
      });
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.set((i - 2) * 2.4, i === 2 ? 0.9 : 0.75, i % 2 ? -1.5 : 1.4);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      group.add(mesh);
    }
    scene.add(group);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.target.set(0, 0.5, 0);
    controls.maxPolarAngle = Math.PI / 2.02;
    let frame = 0;
    let animationId;
    const animate = () => {
      animationId = requestAnimationFrame(animate);
      frame += 0.006;
      group.children.forEach((item, index) => {
        item.rotation.y += 0.002 + index * 0.0003;
        item.position.y = (index === 2 ? 0.9 : 0.75) + Math.sin(frame + index) * 0.08;
      });
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    const resize = () => {
      const width = host.clientWidth;
      const height = host.clientHeight;
      if (!width || !height) return;
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.setSize(width, height);
    };
    const observer = new ResizeObserver(resize);
    observer.observe(host);
    return () => {
      cancelAnimationFrame(animationId);
      observer.disconnect();
      controls.dispose();
      scene.traverse((item) => {
        if (item.geometry) item.geometry.dispose();
        if (item.material) {
          const materials = Array.isArray(item.material) ? item.material : [item.material];
          materials.forEach((material) => material.dispose());
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  function resetView() {
    setView("orbit");
    const canvas = mountRef.current?.querySelector("canvas");
    if (canvas) canvas.dispatchEvent(new Event("aura-reset-view"));
    // Re-mounting the scene restores its default camera.
    setObjects((value) => value + 1);
  }

  return (
    <section className="aura-world-page">
      <header className="aura-world-header">
        <div>
          <div className="aura-world-eyebrow">AURA ENVIRONMENT / PREVIEW</div>
          <h1>3D World</h1>
          <p>Interactive virtual environment for AURA's digital-twin and simulation workspace.</p>
        </div>
        <div className="aura-world-status"><span /> Browser 3D renderer</div>
      </header>
      <div className="aura-world-layout">
        <div className="aura-world-viewport">
          <div className="aura-world-toolbar">
            <span><Box size={14} /> WORLD VIEWPORT</span>
            <button type="button" onClick={resetView} title="Reset scene"><RotateCcw size={15} /></button>
          </div>
          <div className="aura-world-canvas" ref={mountRef} key={objects} />
          <div className="aura-world-hint"><Maximize2 size={13} /> Drag to orbit · Scroll to zoom · Right-drag to pan</div>
        </div>
        <aside className="aura-world-panel">
          <div className="aura-world-panel-title">Scene overview</div>
          <div className="aura-world-stat"><span>Scene</span><strong>Default environment</strong></div>
          <div className="aura-world-stat"><span>Objects</span><strong>5 primitives</strong></div>
          <div className="aura-world-stat"><span>Renderer</span><strong>Three.js / WebGL</strong></div>
          <div className="aura-world-divider" />
          <div className="aura-world-panel-title">Simulation bridge</div>
          <div className="aura-world-bridge"><span className="aura-world-dot" /> Webots not connected</div>
          <p className="aura-world-note">This is a frontend 3D preview. Live Webots synchronization, physics, sensors and robot control require a simulation bridge and are not enabled yet.</p>
          <div className="aura-world-help"><CircleHelp size={15} /> Use mouse controls to explore the scene.</div>
        </aside>
      </div>
    </section>
  );
}
