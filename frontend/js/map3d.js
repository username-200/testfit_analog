// Optional simplified 3D extrusion, loaded lazily only when the user
// enables it (spec: 3D must be optional and off by default, no shadows
// or reflections, safe for weak PCs). Uses Three.js loaded from
// frontend/vendor - no CDN dependency.
let modulePromise = null;

async function loadThree() {
  if (!modulePromise) {
    modulePromise = Promise.all([
      import("../vendor/three/three.module.min.js"),
      import("../vendor/three/OrbitControls.js"),
    ]);
  }
  return modulePromise;
}

export async function renderMap3D(containerId, { site, buildings = [] }) {
  const [THREE, { OrbitControls }] = await loadThree();
  const container = document.getElementById(containerId);
  if (!container) return null;
  container.innerHTML = "";

  const width = container.clientWidth || 600;
  const height = container.clientHeight || 480;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0a1119);

  const camera = new THREE.PerspectiveCamera(50, width / height, 0.1, 5000);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(width, height);
  renderer.shadowMap.enabled = false; // explicitly no shadows, per spec constraint
  container.appendChild(renderer.domElement);

  const light1 = new THREE.HemisphereLight(0xffffff, 0x223344, 1.1);
  scene.add(light1);

  // Site boundary outline
  let cx = 0;
  let cy = 0;
  let extent = 100;
  if (site && site.boundary) {
    const ring = site.boundary.coordinates[0];
    const xs = ring.map((p) => p[0]);
    const ys = ring.map((p) => p[1]);
    cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    extent = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 20);

    const shape = new THREE.Shape(ring.map(([x, y]) => new THREE.Vector2(x - cx, y - cy)));
    const geom = new THREE.ShapeGeometry(shape);
    const mat = new THREE.MeshBasicMaterial({ color: 0x1c2b38, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(geom, mat);
    mesh.rotation.x = -Math.PI / 2;
    scene.add(mesh);

    const edgeGeom = new THREE.EdgesGeometry(geom);
    const edges = new THREE.LineSegments(edgeGeom, new THREE.LineBasicMaterial({ color: 0x4fa3e3 }));
    edges.rotation.x = -Math.PI / 2;
    scene.add(edges);
  }

  for (const b of buildings) {
    const ring = b.footprint.coordinates[0];
    const shape = new THREE.Shape(ring.map(([x, y]) => new THREE.Vector2(x - cx, y - cy)));
    const height = b.height_m || 3;
    const geometry = new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false });
    const material = new THREE.MeshLambertMaterial({ color: 0x6fd0a8 });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.rotation.x = -Math.PI / 2;
    scene.add(mesh);
  }

  camera.position.set(0, extent * 1.4, extent * 1.4);
  camera.lookAt(0, 0, 0);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 0, 0);
  controls.enableDamping = false;

  let stopped = false;
  function animate() {
    if (stopped) return;
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();

  return {
    dispose() {
      stopped = true;
      renderer.dispose();
    },
  };
}
